# Local development and foundation checks

U01 provides the application scaffold; U02 adds internal PostgreSQL persistence; U03 adds anonymous session APIs and ownership middleware. Uploads, scoring, AI providers, document editing and frontend workspace integration remain assigned to later units. The root page labels tailoring as unavailable. See [session API usage and cookie policy](SESSIONS.md) and retain the [U00 feasibility boundary](../experiments/document_feasibility/feasibility_report.md).

## Prerequisites and configuration

Use Python 3.12, uv 0.11.16 and Node 24.3.0 (the verified Node version is also in `frontend/.node-version`). Docker with the Compose plugin is required for the container route. The Python environment and frontend dependency tree are separate from the U00 environment.

From the repository root in PowerShell:

```powershell
Copy-Item .env.example .env
Copy-Item frontend/.env.example frontend/.env.local
```

The root `.env` is server/Compose configuration. The frontend example contains only `NEXT_PUBLIC_API_BASE_URL`. Do not copy private keys into variables beginning `NEXT_PUBLIC_`, and do not copy the server environment into frontend configuration. Actual environment files are ignored by Git. The committed credentials are local-development placeholders, not production secrets.

`DATABASE_URL` is required and must identify a PostgreSQL database. Configuration is validated before the server starts; missing/invalid settings fail without echoing their values. Positive resource limits and a readiness timeout of at most ten seconds are validated. Explicit browser origins are required; production origins use HTTPS. Free-only inference is fixed on and unapproved fallback off, but **no inference endpoint/provider is enabled in U01**. `AI_PROVIDER=groq` is configuration vocabulary only.

U02 creates the database schema through Alembic. Native startup requires `uv run --frozen alembic upgrade head` from `backend/` after configuring `DATABASE_URL` and starting PostgreSQL. Compose runs a dedicated `migrate` service after PostgreSQL becomes healthy; backend startup waits for successful migration completion. Migrations never run implicitly when importing application modules or creating an engine. See [persistence development](PERSISTENCE.md) for rollback and disposable database tests.

## Native applications

Backend, from `backend/`:

```powershell
uv sync --frozen
uv run --frozen alembic upgrade head
uv run --frozen uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 --reload --no-access-log
```

Frontend, in a second terminal from `frontend/`:

```powershell
npm ci
npm run dev
```

Open [the local frontend](http://localhost:3000). Use `localhost` consistently: the default allowed browser origin is `http://localhost:3000`. Add an explicit `http://127.0.0.1:3000` origin if using that address in the browser. The connection button checks backend **liveness**, not database/document-processing readiness.

Next.js's supported Webpack mode is selected explicitly because Turbopack's compiler subprocess failed on the verified Windows host, including outside the sandbox. No remote fonts or external assets are fetched during the build.

For a native production build/run from `frontend/`:

```powershell
npm run build
npm run start
```

The start script copies static/public assets into the generated standalone package and starts that package on loopback. Docker performs the same packaging in its image and binds inside the container to `0.0.0.0`. The public API URL is compiled into the client at build time; rebuild when it changes.

## Health and errors

```powershell
Invoke-RestMethod http://localhost:8000/api/v1/health
Invoke-WebRequest http://localhost:8000/api/v1/ready -SkipHttpErrorCheck
```

Liveness returns 200 without a dependency call. Readiness performs a bounded PostgreSQL `SELECT 1`, closes the connection and returns 200 when available or 503 with a sanitized `SERVICE_UNAVAILABLE` envelope. The documented example expects PostgreSQL on port 5432; an unavailable database deliberately leaves readiness unavailable while liveness/UI remain usable.

All application JSON responses use the [U01 envelope contract](../specs/units/U01-application-foundation/contracts.md), with generated UUIDs in the body and `X-Request-ID` header. Logs contain only allowlisted event metadata, without request paths/query/body, driver exceptions or credentials. Keep Uvicorn access logging disabled as in the commands. Development API docs are available at [the local docs endpoint](http://localhost:8000/docs); production disables them.

## Containers

From the repository root after creating `.env`:

```powershell
docker compose config --quiet
docker compose up --build --wait --wait-timeout 180
docker compose down
```

Compose starts PostgreSQL 17, the backend and the standalone frontend with health-based dependency ordering. Host ports bind only to loopback. The frontend receives only its public API URL; private backend configuration is never forwarded as a blanket environment file. Keep Compose username/password/database values URL-safe, or adjust the container database URL interpolation for encoded credentials. Preserve the named PostgreSQL volume; `down` does not delete it.

**This host has no Docker CLI/engine.** The existing Ubuntu WSL entry cannot start because its backing disk is missing. Compose YAML and service/secret-boundary structure were checked locally, but no image build or container smoke result is claimed. The CI `compose` job performs config validation, image builds, health waits and real HTTP probes when run on a Docker-enabled runner. No system/WSL installation or repair was performed.

## Automated checks

Backend, from `backend/`:

```powershell
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy app
uv run --frozen pytest tests/ --cov=app --cov-report=term-missing --cov-report=xml
```

Backend coverage measures application statements and branches, with an 80% combined minimum. U01 tests use synthetic configuration and mocked connectors plus a real refused loopback connection. U02 additionally requires `TEST_DATABASE_URL` for a disposable real PostgreSQL database; see [test setup and data-reset boundaries](PERSISTENCE.md). No personal or production database is queried. Starlette currently warns that its HTTPX TestClient path is deprecated; the existing locked HTTPX path passes the suite and can be migrated when that test-client interface is adopted.

Frontend, from `frontend/`:

```powershell
npm run lint
npm run typecheck
npm run test -- --run
npm run test:coverage
npm run build
```

Type checking generates Next.js route types first, so a clean checkout does not depend on a previous build. Vitest enforces 80% statement/function/line/branch coverage for `lib`, UI components and the root page; Next.js configuration/framework internals and developer scripts are not included in that business-logic figure. ESLint 9 remains pinned because ESLint 10 caused transitive Next.js plugin peer conflicts; npm reports the older major's deprecation. The verified dependency install reported zero npm vulnerabilities.

To verify production server-secret exclusion, use public **test canaries only**, from `frontend/`:

```powershell
$env:GROQ_API_KEY='U01_PRIVATE_PROVIDER_CANARY_7d82'
$env:DATABASE_URL='U01_PRIVATE_DATABASE_CANARY_5b41'
npm run build
npm run check:client-secrets
Remove-Item Env:GROQ_API_KEY,Env:DATABASE_URL
```

Keep `NEXT_PUBLIC_API_BASE_URL` configured as above. The check requires those exact canary values and scans client JS/CSS/maps and prerendered HTML/RSC. They are not keys and are never sent to a provider. The CI frontend job seeds the same canaries during both build and scan.

Optional real browser smoke: start the native apps with the backend configured to a deliberately unavailable database and run `.venv-u00/Scripts/python.exe scripts/smoke_u01.py` from the repository root. This reuses U00's existing Playwright environment without adding a production dependency. It verifies liveness/readiness, desktop/mobile layout, connection/failure/retry behavior and browser runtime errors. Its default Chromium path targets the verified Windows host.

## CI and unit boundaries

[GitHub Actions](../.github/workflows/ci.yml) defines independent backend/frontend checks and a dependent Compose smoke job. Native equivalents were executed locally; there is no remote or hosted run to claim. No Git push, publishing, deployment or subsequent unit is authorized by U01.

The framework setup follows the official [Next.js installation](https://nextjs.org/docs/app/getting-started/installation), [shadcn manual setup](https://ui.shadcn.com/docs/installation/manual) and [FastAPI settings](https://fastapi.tiangolo.com/advanced/settings/) documentation. Application versions and actual checks are recorded in the [U01 test report](../specs/units/U01-application-foundation/test-report.md).
