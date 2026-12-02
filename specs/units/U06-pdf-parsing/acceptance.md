# U06 acceptance gates

- U06-T01–T12 must pass with deterministic synthetic PDFs; font corruption uses an actual damaged ToUnicode map, not a mocked provider/parser result.
- Source bytes/hash, exact decoded visible text, CDM schema round trip, deterministic IDs, unknown-section protection, safe links, tables, image identity and unsupported-layout warnings must pass.
- Native process limits, timeout, cancellation, bounded output, sanitized failure, credential exclusion and cleanup must pass.
- Actual PostgreSQL must initialize a real parser output through U05 without allowing cross-session or repeated initialization. Existing concurrency/stale/rollback guards must continue passing.
- All backend tests including prior units/security, unchanged frontend tests and U00 fidelity regressions must pass. Measure backend >=80% and parser core >=90% coverage.
- Record actual counts/coverage/limitations in test-report.md. Do not start U07.
