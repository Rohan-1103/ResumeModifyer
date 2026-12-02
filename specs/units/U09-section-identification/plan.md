# U09 implementation plan

1. Read constitution, PRD, architecture, U09 requirements and existing CDM/parser/persistence contracts.
2. Define mandatory alias/category/table/missing/unknown/duplicate/ambiguity cases alongside frozen source-bound annotation contracts.
3. Implement deterministic recognition with protected context, scope boundaries, exact spans and bounded work; expose only a disconnected classifier protocol.
4. Verify hostile/stale/source/Unicode inputs, real PDF/DOCX/OCR integrations and unchanged stored PostgreSQL baselines.
5. Run full regressions/static checks, record actual coverage/evidence, document limitations and stop before U10.
