# U11 plan

1. Read constitution, PRD/architecture/current unit and U05/U09/U10 contracts and tests.
2. Reuse U05's exact protected serialization, expose it without changing policy-1.0 checksums.
3. Add read-only original/current/mode guards for operation footprints and completed candidates alongside mandatory/adversarial tests.
4. Add owned adapters over existing repositories, verifying authoritative stored mode/baseline/revision without writing or approving.
5. Exercise real PostgreSQL ownership/staleness/corrupt-state checks and actual parser-to-protection-to-render fidelity; retain existing immutable database triggers.
6. Run complete backend/frontend/U00/U10 regressions, coverage/static checks; document actual evidence/limitations and stop before U12.
