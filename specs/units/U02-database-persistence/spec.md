# U02 Database and persistence

Authorized 2026-11-29 by “Start U02,” against PRD Unit U02 and architecture section 23. This records the approved PRD scope as concrete implementation contracts.

Implement SQLAlchemy 2 asynchronous PostgreSQL persistence, Alembic upgrade/downgrade, repository interfaces and transactional units of work. Entities: sessions, resumes, job descriptions (shared demo or session-owned custom), workflows, proposed changes, skill confirmations, resume analysis, generation jobs, export files and architectural AI usage records. Use UUID identifiers, timezone-aware timestamps and JSONB payloads. No real personal data or provider calls.

Database constraints must reject invalid ownership links, duplicate active resumes/workflows, invalid versions and invalid JD ownership. Custom JDs cascade with sessions; shared demos survive. A workflow can reference only its session's resume and either its own custom JD or a shared demo. Child records inherit ownership through their workflow. Immutable original CDM/source identity/protected hash must not be updated; only a repository revision compare-and-swap can update the working document. The repository is an internal persistence boundary, not an approval or document-validation API: future patch services must validate protected content, mode and approvals before invoking it.

Dependencies: U01 native checks passed; its Docker and hosted-CI verification remain pending. U02 must not infer those checks passed. SQLAlchemy supplies typed ORM/transactions, Alembic versioned schema evolution, pytest-asyncio deterministic async tests. Reuse U01 asyncpg, settings and error/logging boundaries. No SQLite substitution for mandatory PostgreSQL tests.

Out of scope: U03 session tokens/cookies/API/expiration policy, uploads, CDM schema, AI, proposal application, job workers, cleanup orchestration and UI. No subsequent unit is authorized.

Acceptance: U02-T01–T09 pass against actual PostgreSQL; migration upgrade/base/upgrade and schema drift check pass; stale/concurrent updates are rejected and cross-session reads/writes are denied; rollback preserves previous committed state; regression, lint, types and measured coverage pass. No mandatory skips may count as completion. Record actual results in test-report.md and commit U02 separately.
