# U01 test report

Date and authorization: 2026-11-29, user's “Go ahead with U01.”

Status: **IMPLEMENTED; NATIVE CHECKS PASS. Container/hosted-CI verification pending.** Do not interpret this as a fully verified container release or an observed successful GitHub Actions run. U02 has not started.

## Implementation

Created the Next.js App Router/TypeScript frontend with Tailwind and a shadcn-style Button, explicit public environment adapter, validated API client and a minimal responsive preview. Its connection check uses actual backend liveness; no upload/tailoring functionality is simulated.

Created the FastAPI application factory with private Pydantic Settings, structured allowlisted logs, generated request IDs, safe error envelopes, explicit CORS origins, database-independent liveness and bounded PostgreSQL readiness. The readiness adapter closes/terminates connections as required. Private database/provider values are not serialized or logged. Free-only and disabled-fallback policies fail closed, and no AI endpoint/provider is enabled.

Added separate locked environments, safe example configuration, non-root Dockerfiles, a three-service Compose definition with health-based dependency ordering, and backend/frontend/Compose CI jobs. U02 schema, ORM, migrations and persistence are absent. U00 files and document contracts were not changed.

## Files

Created:

- `backend/app/main.py`, `api/v1/system.py`, `core/config.py`, `core/logging.py`, `core/readiness.py`, `core/responses.py`, package initializers.
- `backend/tests/conftest.py`, `tests/unit/test_settings.py`, `test_system.py`, `tests/integration/test_probe.py`, `tests/security/test_boundaries.py`.
- `backend/pyproject.toml`, `uv.lock`, `.python-version`, `Dockerfile`, `.dockerignore`.
- `frontend/app/layout.tsx`, `page.tsx`, `globals.css`; `components/connection-status.tsx`, `components/ui/button.tsx`; `lib/api.ts`, `env.ts`, `utils.ts`.
- `frontend/tests/setup.ts`, `api.test.ts`, `env.test.ts`, `page.test.tsx`; `vitest.config.ts`.
- `frontend/package.json`, `package-lock.json`, `tsconfig.json`, `next.config.ts`, `eslint.config.mjs`, `postcss.config.mjs`, `components.json`, `.env.example`, `.node-version`, `Dockerfile`, `.dockerignore`, `public/.gitkeep`.
- `frontend/scripts/start.mjs`, `check-client-secrets.mjs`, root `scripts/smoke_u01.py`.
- Root `.env.example`, `docker-compose.yml`, `.github/workflows/ci.yml`, `docs/DEVELOPMENT.md`, six U01 unit documents and measured evidence snapshots.

Modified root `.gitignore` and `README.md`. Existing `AGENTS.md`, constitution, source PRD/architecture and U00 experiment remain intact. Generated environments, build output, route types, coverage working files and screenshots are ignored; measured JSON/XML snapshots are retained in `evidence/`.

## Actual tests and coverage

| Final suite / grouping | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend unit | 23 | 0 | 0 |
| Backend security | 5 | 0 | 0 |
| Backend adapter/integration | 4 | 0 | 0 |
| Frontend API client | 9 | 0 | 0 |
| Frontend configuration | 8 | 0 | 0 |
| Frontend root/UI | 6 | 0 | 0 |
| Existing U00 regression | 80 | 0 | 0 |
| **Total** | **135** | **0** | **0** |

Backend final suite: **32 passed in 4.97 seconds**, with one upstream Starlette TestClient/HTTPX deprecation warning. Frontend final suite after clean `npm ci`: **23 passed in 5.93 seconds**. U00 regression: **80 passed in 76.31 seconds**, including real Chromium/Word checks. No mandatory test was skipped. Browser smoke is additional verification, not counted as another pytest/Vitest test.

Backend coverage: 163/165 statements (**98.7879%**) and 16/18 branches (**88.8889%**); combined coverage **97.8142%**, exceeding the configured 80% gate. Frontend measured scope (`lib`, components and root page): 51/51 statements (**100%**), 44/44 lines (**100%**), 12/12 functions (**100%**), 34/36 branches (**94.4444%**), exceeding all configured 80% gates. Framework/configuration/developer scripts are not included in the frontend business-logic coverage figure. These small foundation modules are not the future product's critical business engines.

See [backend tests](evidence/backend-tests.xml), [backend coverage](evidence/backend-coverage.json), [frontend tests](evidence/frontend-tests.xml), [frontend coverage](evidence/frontend-coverage.json) and [U00 regression](evidence/u00-regression.xml).

## Acceptance verification

| Gate | Observed result |
| --- | --- |
| U01-T01 valid settings | Pass: required private URL, typed limits, defaults and policy settings |
| U01-T02 missing settings | Pass: named-field validation failure without input echo |
| U01-T03 invalid numerics | Pass: nonnumeric, zero, negative and over-limit values rejected |
| U01-T04 liveness | Pass: 200 and standard UUID envelope; no database call |
| U01-T05 unavailable database | Pass: real refused loopback connection returns safe 503; adapter success/query/close/timeout/terminate paths also tested |
| U01-T06 frontend root | Pass: render, loading/success/safe failure, duplicate prevention and cancellation |
| U01-T07 normalized errors | Pass: HTTP/validation/unhandled server exceptions, network and malformed client envelopes; no private detail leaks |
| U01-T08 production secret boundary | Pass: explicit public allowlist; production API does not leak settings; real build with seeded server-only canaries excludes them from 37 public JS/CSS/map/HTML/RSC artifacts |
| Backend quality | Ruff check/format pass (15 Python files); mypy pass (10 app source files) |
| Frontend quality | ESLint, Next route type generation/TypeScript and production Webpack build pass |
| Frozen environments | `uv sync --frozen --offline` succeeds; clean `npm ci` succeeds; npm reports zero vulnerabilities |
| Real native apps | Uvicorn and standalone Next server start through documented commands; HTTP/browser smoke passes |
| Visual/mobile | Desktop 1440×1000 and mobile 390×844 reviewed; no horizontal overflow or unhandled browser errors; connection failure/retry passes |
| Compose definition | YAML and service/secret-boundary structure pass static inspection only |
| Docker image/Compose runtime | **Not run: Docker CLI/engine unavailable** |
| Hosted CI | **Not run: no authorized remote publication/run was performed** |

The full U01 acceptance gate requiring observed CI success remains unverified. CI configuration is provided and local command equivalents pass; this report does not substitute those facts for a hosted run. The database-success HTTP unit case uses an overridden dependency and the successful driver lifecycle test uses a mock connection. No real healthy PostgreSQL/Compose result is claimed locally.

## Commands and environment

Reproduction commands are in [DEVELOPMENT.md](../../../docs/DEVELOPMENT.md). The final backend run used `pytest tests -q --basetemp=../specs/units/U01-application-foundation/artifacts/pytest --cov=app --cov-report=term-missing --cov-report=json:../specs/units/U01-application-foundation/artifacts/backend-coverage.json --cov-report=xml --junitxml=../specs/units/U01-application-foundation/artifacts/backend-tests.xml --tb=short`; strict markers are configured in `pyproject.toml`.

The frontend final evidence run used `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U01-application-foundation/artifacts/frontend-tests.xml`. Production build and scan used the documented public test canaries, not real credentials. `scripts/smoke_u01.py` ran against owned loopback servers and recorded [native/browser evidence](evidence/smoke.json). Desktop/mobile screenshots remain in the ignored `artifacts/` directory.

Verified versions: Python 3.12.14; uv 0.11.16; FastAPI 0.165.0; Uvicorn 0.55.0; Pydantic 2.14.4; Pydantic Settings 2.16.3; asyncpg 0.32.0; Node 24.3.0; npm 11.19.0; Next.js 16.4.6; React 19.3.1; Tailwind 4.3.5; TypeScript 6.0.3; Vitest 5.1.2. Lockfiles record the complete resolved dependency sets.

## Corrections and known limitations

Sandboxed backend tests stalled while entering local threaded HTTP tests; authorized unsandboxed execution completed. Initial test log capture was attached before pytest's per-test stream capture; the security test now inspects the actual JSON handler through its own stream. Public URL refinement now catches invalid URLs before throwing a safe configuration message. A Vitest hook initially returned a mock function that the newer runner treated as cleanup; it now returns void. All final suites pass after these corrections.

Turbopack failed at its CSS compiler subprocess both inside and outside the sandbox. The documented dev/build commands use supported Webpack mode, which built successfully. The native production launcher uses the standalone package and copies assets, avoiding the warning from `next start` with standalone output.

ESLint 10 introduced transitive Next.js plugin peer conflicts; compatible ESLint 9.39.5 remains locked. npm reports that major's deprecation, so updating the lint dependency chain is technical debt. Starlette warns about its existing HTTPX TestClient path; the locked suite still passes. Neither warning is hidden or counted as a failure/skip.

No Docker CLI/engine is present. An existing Ubuntu WSL registration was inspected as an alternative, but its missing VHDX prevents startup; no system/WSL repair was attempted. Image builds, health-ordered Compose startup and real healthy database connectivity remain pending on a Docker-enabled host. A Compose smoke job is included in CI to exercise those paths. Docker images use version tags rather than immutable digests; deployment hardening belongs to U34.

No document processing, AI calls, provider/model enablement, ORM/schema, sessions, deployment or remote Git push occurred. No real personal data or secrets were used in tests. U00 files are unchanged and its regression suite passes.

## Delivery and boundary

Delivery branch: `feat/U01-application-foundation`. Commit subject: `feat(U01): add tested application foundation` (resolve the hash from local history after delivery). Stop before U02, as required by the user's development rules. Full container/hosted-CI verification is explicitly pending; no subsequent unit is automatically authorized.
