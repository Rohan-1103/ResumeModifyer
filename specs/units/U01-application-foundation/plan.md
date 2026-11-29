# U01 implementation plan

1. Read PRD/constitution/architecture, inspect U00 and record the assigned scope.
2. Define public/private configuration and response contracts; write mandatory and adverse-path tests alongside implementation.
3. Add the FastAPI app factory, settings, safe error/logging middleware and bounded PostgreSQL readiness probe.
4. Add the minimal Next.js root page, Tailwind/shadcn button, public environment validation and typed API client.
5. Resolve and lock dependencies; run backend tests/lint/types and frontend tests/lint/types/production build.
6. Run real local HTTP smoke checks and browser checks, including unavailable database and server-secret exclusion.
7. Add Compose and CI with the same checked commands; validate configuration and container execution when available.
8. Record exact results, coverage, files and blockers; preserve U00; commit U01 and stop before U02.

Dependency purposes: FastAPI/Uvicorn serve HTTP; Pydantic Settings validates configuration; asyncpg probes PostgreSQL without introducing U02 persistence; HTTPX/pytest/coverage test the API; Ruff/mypy check Python. Next/React/TypeScript serve the frontend; Tailwind and shadcn-style component dependencies implement the base UI; Zod validates the public boundary/API envelope; Vitest/Testing Library/jsdom/coverage test client behavior; ESLint checks frontend code. Native PostgreSQL is infrastructure only.
