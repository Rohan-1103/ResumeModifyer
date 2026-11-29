# U03 test report

Implementation/verification date: **2026-11-30** (Asia/Calcutta). Authorization: user's “Make U03,” against the PRD's assigned U03 scope.

**Final status: PASS for U03 acceptance.** Actual PostgreSQL and Chromium checks pass. Docker/Compose runtime and hosted CI remain unverified; no deployment or hosted run is claimed. U04 has not started.

## Implementation summary

Added 256-bit cryptographically random URL-safe session bearers and SHA-256-only database storage; validated session TTL/cookie settings; host-only HttpOnly/SameSite=Lax cookies with Secure mandatory in production; creation, restoration and reset APIs. JSON explicitly returns session timestamps/id and active workspace references, never bearer/hash/document payloads.

Authentication middleware resolves the owner by locked hash lookup, checks inactivity/stored/absolute expiry and status, refreshes activity without moving backward, and caps expiry at creation time plus the absolute TTL. It supplies server-owned request context and a transactional repository boundary to private API routes. Request mutations commit before cookie emission; error responses and exceptions roll back. Reset deletes the session through U02 cascades and clears its cookie. Concurrent restore/reset serialize without reviving deleted sessions.

Enabled credentialed CORS for explicit origins and supported GET/POST/DELETE methods. Cookie-authenticated writes require the X-Resume-Client marker; Origin/Fetch Metadata and duplicate-cookie/header checks reject cross-site or ambiguous requests. Client-supplied session IDs cannot replace cookie ownership. Health/readiness stay public. Application lifespan now disposes owned lazy database engines; callers retain ownership of explicitly injected instances.

## Files created

- `backend/app/api/v1/sessions.py`.
- `backend/app/sessions/__init__.py`, `service.py`, `cookies.py`, `context.py`, `middleware.py`.
- `backend/tests/unit/test_session_policy.py`, `backend/tests/persistence/test_sessions.py`.
- `scripts/smoke_u03.py`, `docs/SESSIONS.md`.
- U03 `spec.md`, `contracts.md`, `acceptance.md`, `plan.md`, `tasks.md`, `test-report.md`, and the measured evidence snapshots below.

## Files modified and affected contracts

- `backend/app/core/config.py`: bounded inactivity/absolute TTLs, safe cookie name, development Secure option, production enforcement and policy consistency validation.
- `backend/app/db/repositories.py`: extend SessionStore/SessionRepository with locked hash lookup and flush; existing get/add/delete behavior unchanged.
- `backend/app/main.py`: engine lifespan, ownership middleware, session router, 410 normalization and explicit credentialed CORS.
- `.env.example`, `docker-compose.yml`: server-only session configuration; frontend environment remains public-URL-only.
- `.gitignore`, root `README.md`, `docs/DEVELOPMENT.md`, `docs/PERSISTENCE.md`: stage, commands, boundaries and artifact ignores.

No dependency, lockfile, database schema/migration, frontend source or U00 experiment file changed. U01's read-only/no-credentials CORS policy intentionally changes to support session APIs; the safe health/readiness/error contracts remain unchanged. All affected U01/U02 regressions were rerun.

## Actual test results

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend isolated unit (including 27 new session cases) | 52 | 0 | 0 |
| Backend adapter/HTTP integration | 4 | 0 | 0 |
| Backend real PostgreSQL integration (including 26 new session/security cases) | 70 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| Frontend regression | 23 | 0 | 0 |
| U00 document-fidelity regression | 80 | 0 | 0 |
| **Total unique cases** | **234** | **0** | **0** |

U03 adds **53** cases to the previous 181. Security checks in the PostgreSQL suite are not double-counted in the separate existing security row. The browser smoke is additional observed verification, not another pytest/Vitest case.

Final backend execution: **131 passed in 22.09 seconds**, with the existing one upstream Starlette HTTPX TestClient deprecation warning. Frontend: **23 passed**, Vitest duration **6.68 seconds**. U00: **80 passed in 36.50 seconds**, including its real native document/browser fidelity checks. No mandatory test was skipped or substituted with SQLite. Ordinary policy tests mock the repository; API/ownership/rollback/concurrency tests use actual PostgreSQL.

Final backend command, from `backend/`, after setting TEST_DATABASE_URL to the disposable database:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U03-session-management/artifacts/pytest --cov=app --cov-config=pyproject.toml --cov-report=term-missing --cov-report=json:../specs/units/U03-session-management/artifacts/backend-coverage.json --junitxml=../specs/units/U03-session-management/artifacts/backend-tests.xml --tb=short
```

Frontend command: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U03-session-management/artifacts/frontend-tests.xml`. U00, from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U03-session-management/artifacts/u00-regression --junitxml=specs/units/U03-session-management/artifacts/u00-regression.xml --tb=short`. Real browser verification: `.venv-u00/Scripts/python.exe scripts/smoke_u03.py` against owned local API/frontend servers and the isolated database.

## Actual coverage and quality

- Backend statements **551/557 (98.9228%)**; branches **70/72 (97.2222%)**; combined **98.7281%**, exceeding the configured 80% gate.
- Session service/cookies/context/middleware: **131/131 statements and 26/26 branches (100%)**. This is the measured authentication/expiry/ownership core, not coverage of future business engines.
- Session API adapter reports **22/26 statements (84.6154%)**; no 100% coverage claim is made for that module. Existing settings retain two uncovered statements/branches. Protocol declarations are excluded by the coverage framework's normal rules.
- Unchanged frontend measured scope: **51/51 statements (100%)**, **44/44 lines (100%)**, **12/12 functions (100%)**, **34/36 branches (94.4444%)**.
- Ruff check/format pass: **34 backend Python files**; strict mypy pass: **20 app source files**. The new optional browser helper separately passes Ruff check/format. `uv sync --frozen --offline` passes with **40 installed packages**; lockfile is unchanged.
- CI/Compose YAML and server-only session environment structure pass static checks. These checks do not imply image builds or Compose runtime success.

## Acceptance verification

| Gate | Observed result |
| --- | --- |
| U03-T01 secure unique creation | PASS: stdlib cryptographic 32-byte generator; 100 distinct correctly encoded test bearers; API creates persisted UUID session |
| U03-T02 restoration | PASS: POST/GET return same cookie session; actual Chromium reload restores same UUID; active workspace references returned without document contents |
| U03-T03 invalid token | PASS: missing, malformed, non-ASCII, unknown, injection strings, oversized and duplicate credentials denied; invalid POST never creates replacement session |
| U03-T04 expiration | PASS: exact idle/stored/absolute boundaries and inactive statuses denied; retained cookies cannot bypass server expiry; 410 clears cookie |
| U03-T05 activity | PASS: real database activity updates and unit boundary tests cap expiry at absolute limit; backward clock cannot regress activity |
| U03-T06 hash-only storage | PASS: persisted hash differs from bearer; bearer/hash absent from JSON and captured application logs |
| U03-T07 secure cookies | PASS: production create/refresh/delete flags, no Domain, bounded lifetime, zero-age clearing, secure prefix validation; browser JavaScript cannot read HttpOnly cookie |
| U03-T08 ownership | PASS: query/body/header IDs cannot switch owner; explicit foreign owner and scoped resource reads denied; independent Chromium contexts remain separate |
| U03-T09 reset | PASS: old token rejected, cookie cleared, owned records cascade, shared demo survives, subsequent explicit create gets new session; browser reset leaves other context valid |
| CSRF/CORS | PASS: allowed credentialed preflight and real browser requests; forbidden/null/duplicate origins, duplicate/wrong/missing marker and cross-site metadata rejected without writes |
| Transaction integrity | PASS: handler error rolls back activity/data; simulated pre-commit failure issues no bearer and persists no session; actual concurrent locked restore/reset cannot resurrect deleted row |
| Lifecycle/regression | PASS: owned engine disposed on shutdown, borrowed engine retained; U01/U02 including migration rollback/drift and U00/frontend regressions pass |

## Environment and retained evidence

Python **3.12.14**, PostgreSQL **17.12**, and the unchanged U02/U01 dependency locks. Reused the checksum-verified portable PostgreSQL binary already in ignored workspace cache. Created a new disposable `resume_modifier_u03_test` database on `127.0.0.1:55432`, owned by `u02_owner` with **rolsuper=false, rolcreatedb=false, rolcreaterole=false**. Migration remains `0001`. Tests did not access production data, system PostgreSQL directories, real API keys or external AI providers.

Actual Chromium used two isolated contexts against the native Next server and Uvicorn. It verified cookie creation, same-session POST restoration after reload, HttpOnly invisibility to document.cookie, absent bearer in JSON, independent sessions, credentialed CORS/preflight and reset isolation. Raw cookie values were never written to evidence. Owned API/frontend processes and PostgreSQL cluster were stopped; test ports closed after verification.

Snapshots: [backend tests](evidence/backend-tests.xml), [backend coverage](evidence/backend-coverage.json), [frontend tests](evidence/frontend-tests.xml), [frontend coverage](evidence/frontend-coverage.json), [U00 regression](evidence/u00-regression.xml), [browser verification](evidence/browser.json), [PostgreSQL environment](evidence/postgres.json). All report values come from these executed runs. The framework XML retains its generated paths/timestamps; user-facing dates here use Asia/Calcutta.

## Corrections, limitations and technical debt

An initial sandboxed test runner stalled and was stopped; authorized execution outside the sandbox completed. Initially identical unit/integration test basenames caused pytest collection conflict; the policy file was renamed before the final complete run. Type inference for locked lookup was tightened to an explicitly typed result. Final lint/types and every mandatory test pass.

No U03 blocker remains. Docker/Compose runtime and hosted CI execution are still unavailable/unobserved. Their definitions are maintained; no remote push, publication or deployment occurred. Frontend source did not change, so its historical production build was not repeated; its regressions and actual browser runtime were checked.

The frontend root is still the U01 preview. U03 backend restoration works on browser reload with explicit credentialed API calls; automatic workspace UI integration belongs to U25. SameSite=Lax requires same-site frontend/API hosting. Non-browser callers can omit Origin but must supply the non-secret write marker; authorization still requires the bearer. Public future API routes must be deliberately added to the middleware allowlist. No token recovery/rotation, scheduled cleanup, physical file deletion or rate-limiting engine was added; these remain outside U03. Expired rows stay inaccessible until the later cleanup unit. Long-running handlers must use later job orchestration to avoid holding session row locks. Existing ESLint/Starlette deprecation debt remains unchanged.

## Delivery and boundary

Branch: `feat/U03-session-management`. Commit subject: `feat(U03): add secure anonymous session management` (resolve hash from local history). U03 acceptance passes. Stop before U04 and await the user's next explicit unit assignment.
