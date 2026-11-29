# U02 test report

Date: 2026-11-29. Authorization: user's “Start U02.”

**Final status: PASS for U02's mandatory PostgreSQL acceptance criteria.** Docker/Compose execution and hosted CI remain unverified; no container release or hosted run is claimed. U03 has not started.

## Implementation summary

Implemented SQLAlchemy asynchronous PostgreSQL persistence, typed repository protocols, scoped repositories, explicit commit/rollback transaction contexts and Alembic migration `0001`. The schema contains sessions, resumes, shared/custom JDs, workflows, proposals, confirmations, analysis, generation jobs, exports and architectural AI usage records. JSON payloads use JSONB; timestamps are timezone aware and identifiers use UUIDs.

Composite foreign keys and database triggers prevent cross-session workflow links and ownership transfer. Partial unique indexes enforce one active resume/workflow per session. Database guards preserve original CDM, source identity and protected hash. A working-document compare-and-swap updates only the matching owner/id/revision and increments the revision atomically. Session cascades remove owned metadata/custom JDs while preserving shared demos.

Repositories flush without committing. The transaction context commits on success and rolls back on database exceptions, Python exceptions and cancellation. Engines are lazy, disable SQL echo, hide parameters, bound connection establishment and expose explicit disposal. No API route, frontend feature, AI operation, token/cookie policy or document-processing behavior was added.

## Files created

- `backend/app/db/__init__.py`, `models.py`, `database.py`, `repositories.py`.
- `backend/alembic.ini`, `migrations/env.py`, `migrations/script.py.mako`, `migrations/versions/0001_u02_persistence_foundation.py`.
- `backend/tests/persistence/conftest.py`, `test_migrations.py`, `test_readiness.py`, `test_repositories.py`; `backend/tests/unit/test_database.py`.
- `docs/PERSISTENCE.md`; U02 `spec.md`, `plan.md`, `contracts.md`, `acceptance.md`, `tasks.md`, `test-report.md`, plus the evidence snapshots listed below.

## Files modified

- `backend/pyproject.toml`, `backend/uv.lock`: SQLAlchemy/Alembic and pytest-asyncio, documented in the specification; function-scoped async fixtures. Existing dependency versions remain locked.
- `backend/Dockerfile`: include migration files/configuration.
- `docker-compose.yml`: dedicated migration service; backend waits for successful migration completion.
- `.github/workflows/ci.yml`: real PostgreSQL service for the complete backend suite and Compose schema check.
- `.gitignore`: ignore U02 scratch artifacts; root `README.md` and `docs/DEVELOPMENT.md`: current stage and commands.

Existing U01 API/configuration contracts and all frontend/U00 source files are unchanged. The real healthy database readiness case is an additional regression check of the existing U01 endpoint.

## Actual test execution

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend isolated unit | 25 | 0 | 0 |
| Backend existing adapter/HTTP integration | 4 | 0 | 0 |
| Backend real PostgreSQL integration, including security/concurrency | 44 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| Frontend regression | 23 | 0 | 0 |
| U00 document-fidelity regression | 80 | 0 | 0 |
| **Total unique test cases** | **181** | **0** | **0** |

U02 adds 46 cases (44 PostgreSQL, two isolated) to the previous 135. Security/fidelity categories above do not double-count cases. Backend final run: **78 passed in 16.99 seconds**, with the existing single upstream Starlette HTTPX TestClient deprecation warning. Frontend: **23 passed**, Vitest duration **5.06 seconds**. U00: **80 passed in 35.05 seconds**, including its actual native document/browser checks. No mandatory test was skipped or mocked in place of PostgreSQL.

Final backend command, from `backend/`, with `TEST_DATABASE_URL` set to the isolated owner's database:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U02-database-persistence/artifacts/pytest --cov=app --cov-config=pyproject.toml --cov-report=term-missing --cov-report=json:../specs/units/U02-database-persistence/artifacts/backend-coverage.json --junitxml=../specs/units/U02-database-persistence/artifacts/backend-tests.xml --tb=short
```

Frontend command: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U02-database-persistence/artifacts/frontend-tests.xml`. U00 command, from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U02-database-persistence/artifacts/u00-regression --junitxml=specs/units/U02-database-persistence/artifacts/u00-regression.xml --tb=short`.

## Coverage and quality

- Backend statements: **363/365 (99.4521%)**; branches **38/40 (95%)**; combined **99.0123%**, exceeding the configured 80% gate. The two uncovered lines and branches remain in existing U01 settings validation.
- New persistence modules: **200/200 statements and 22/22 branches (100%)**. This covers persistence behavior, not future document protection/approval engines. Protocol declarations are excluded by coverage's normal rules; migrations are validated against PostgreSQL rather than included in application coverage.
- Unchanged frontend: **51/51 statements (100%)**, **44/44 lines (100%)**, **12/12 functions (100%)**, **34/36 branches (94.4444%)** in its configured measured scope.
- Ruff check: pass; Ruff format: **26 Python files** pass; strict mypy: **14 app source files** pass. `uv sync --frozen --offline` passes (**40 installed packages**).
- CI/Compose YAML parsing and static assertions on PostgreSQL service, migration ordering and frontend public-only environment pass. These are static checks, not a container run.

## Acceptance verification

| Gate | Observed result |
| --- | --- |
| U02-T01 session creation | PASS: persisted token hash/status/UUID and timezone-aware timestamps round-trip |
| U02-T02 resume ownership | PASS: correct owner persists; other-owner reads/writes rejected |
| U02-T03 invalid foreign key | PASS: nonexistent owner and cross-session resume/JD workflow links fail in PostgreSQL |
| U02-T04 active resume uniqueness | PASS: duplicate active rejected; inactive history allowed; concurrent insert leaves one active row |
| U02-T05 active workflow uniqueness | PASS: duplicate active rejected; inactive history allowed |
| U02-T06 atomic revision | PASS: revision increment, stale/unknown-owner/inactive rejection, and two independent concurrent transactions yield one success/one conflict |
| U02-T07 rollback | PASS: successful contexts commit; constraint/Python/cancellation failures roll back all writes |
| U02-T08 session cascade | PASS: all owned tables, including proposals/confirmations/analysis/jobs/exports/usage and custom JDs, removed; unrelated session retained |
| U02-T09 shared demo preservation | PASS: demo JD survives owning workflow/session removal and remains readable by another session |
| Migrations | PASS: upgrade, downgrade to base, absence of application tables/guard functions, re-upgrade, revision check, offline SQL and Alembic metadata drift check |
| Integrity/security | PASS: direct SQL and ORM original tampering rejected; ownership transfer, invalid counters/statuses/formats/scores/JSON types rejected; injection strings remain inert JSON data |
| U01 healthy readiness | PASS: actual PostgreSQL connection returns 200 with existing safe response envelope |

## Environment and evidence

Python 3.12.14; PostgreSQL **17.12**; SQLAlchemy **2.0.58**; Alembic **1.20.1**; pytest-asyncio **1.5.0**; existing U01 FastAPI/asyncpg/frontend versions remain unchanged. The official EDB archive was verified against published SHA-256 `520c8c6f19abb3b31fa83ec5e486e2f769eedd7593d94e60a7cda8a5bfb4df91` before extraction in the ignored workspace cache.

A new cluster listened only on `127.0.0.1:55432`. The final run used `resume_modifier_owner_test` owned by `u02_owner`, with **rolsuper=false, rolcreatedb=false, rolcreaterole=false**. Thus migration upgrade/rollback and repository tests ran with database ownership rather than cluster-administrator privileges. The test cluster was shut down cleanly after verification. Existing system PostgreSQL installations/data and WSL were not modified; no system service was installed.

Retained actual snapshots: [backend tests](evidence/backend-tests.xml), [backend coverage](evidence/backend-coverage.json), [frontend tests](evidence/frontend-tests.xml), [frontend coverage](evidence/frontend-coverage.json), [U00 regressions](evidence/u00-regression.xml), [PostgreSQL environment](evidence/postgres.json). No passwords or connection URLs are included in those environment snapshots.

## Corrections, limitations and technical debt

An initial isolated engine test inspected an AsyncEngine wrapper property instead of its synchronous engine; the assertion was corrected. Attempting to reassign bootstrap-owned database objects for a least-privilege run was rejected by PostgreSQL, and that intermediate run failed setup. A fresh database owned by the restricted role resolved the environment issue; all final tests pass there. The final coverage command explicitly uses the backend configuration so branch measurement and the threshold are enforced.

No U02 implementation blocker remains. Docker CLI/engine and hosted CI are unavailable here: image builds, Compose migration startup and a hosted Actions run remain unobserved. The CI service is configured, not reported as executed. U01's historical container/hosted-CI limitation remains open. Frontend source/dependencies did not change, so its U01 production build was not repeated; its regression suite was rerun.

Opaque JSONB payloads and basic state values are foundation contracts; later units must introduce their domain schemas and any necessary migrations. Database ownership integrity does not replace session authentication, approval checks, protected-experience validation or file deletion. These remain with their explicitly assigned units. Raw SQL access is trusted internal access; no public endpoint exposes it. Existing ESLint/Starlette deprecation debt remains unchanged. Container tags remain version tags rather than deployment-pinned digests.

## Delivery and boundary

Delivery branch: `feat/U02-database-persistence`. Commit subject: `feat(U02): add PostgreSQL persistence and repositories` (resolve hash from local history). U02's PostgreSQL migration/repository acceptance passes. No Git push, deployment or U03 implementation was performed. Stop and await the user's next unit authorization.
