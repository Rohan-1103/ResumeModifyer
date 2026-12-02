# PostgreSQL persistence development

U02 is the internal database foundation. U03 now provides [anonymous session APIs](SESSIONS.md) using those repositories; U04 supplies private upload APIs while approval APIs and AI remain unavailable. Read the [persistence contracts](../specs/units/U02-database-persistence/contracts.md) before using repositories.

U05's [typed CDM initializer](CDM.md) validates a trusted producer's document and fills U04 pending original/working/hash values atomically once. It adds no migration/public write route and does not perform parsing. U06/U07 [PDF](PDF-PARSING.md)/[DOCX](DOCX-PARSING.md) output is tested against this adapter; future workflow integration must assess parser results and use it rather than fabricate baseline dictionaries.

Use PostgreSQL 17 and the locked Python environment. Configure server-only `DATABASE_URL` in the root `.env` (or environment); the frontend must never receive it. Native configuration accepts `postgresql://` and `postgresql+asyncpg://`; the ORM normalizes to asyncpg internally. Driver settings disable SQL echo, hide SQL parameters and bound connection establishment. The caller owns engine shutdown through `await database.close()`.

From `backend/`, after PostgreSQL is running:

```powershell
uv sync --frozen
uv run --frozen alembic upgrade head
uv run --frozen alembic current
uv run --frozen alembic check
```

`alembic downgrade base` removes all application tables and their data. Use this only on a disposable database or as an explicitly planned destructive rollback. Reapply with `alembic upgrade head`. No migrations run automatically during application startup. Compose has a separate one-shot migration service and waits for its success before starting the backend; `docker compose --env-file .env.example up --build --wait` uses this order. The backend image contains Alembic configuration and migrations.

Repositories are internal services using an explicit transaction:

```python
database = Database(settings)
try:
    async with database.transaction() as transaction:
        repositories = Repositories(transaction)
        resume = await repositories.resumes.get(owning_session_id, resume_id)
finally:
    await database.close()
```

Import `Database` from `app.db.database` and `Repositories` from `app.db.repositories`. Every transaction uses a separate AsyncSession; never share a transaction between concurrent tasks. Repository writes flush without committing; the context commits on success and rolls back on exceptions, including cancellation. A failed transaction cannot be reused without rollback. Database exceptions are internal and must pass through the API's sanitized error boundary, never be serialized or logged with raw driver details.

All owned reads/writes require a session UUID. SessionRepository is a trusted lifecycle interface for U03, not a public authorization mechanism. Shared demo JDs are created through trusted seed/migration operations; session-scoped repositories can read demos and their own custom JDs, but cannot claim or create shared demos. Session deletion removes metadata and custom JDs through database cascades while preserving demos. File-system deletion and expiry policies belong to later units.

Resume source identity, immutable original CDM and protected hash have database update guards. A revision compare-and-swap modifies only the working document and increments its revision. It is an internal persistence primitive: the later patch service must enforce approval, mode, skills and protected experience before calling it. Opaque JSONB records in U02 do not replace the later typed CDM/proposal schemas. Existing original snapshots must never be replaced to work around these guards.

To execute mandatory database tests, create a **separate disposable PostgreSQL database whose name ends `_test`** and set `TEST_DATABASE_URL`. The test role must own that database and be allowed to create tables/functions; no cluster administrator privileges are needed. Tests apply/drop/reapply schema and truncate all application tables. Never point tests at a live/shared application database. An absent test URL fails the suite; PostgreSQL tests do not skip and never substitute SQLite.

Example using the existing Compose PostgreSQL service, from repository root:

```powershell
docker compose --env-file .env.example up -d postgres
docker compose --env-file .env.example exec -T postgres createdb -U resume_modifier resume_modifier_test
$env:TEST_DATABASE_URL = 'postgresql+asyncpg://resume_modifier:local-development-only@127.0.0.1:5432/resume_modifier_test'
Set-Location backend
uv run --frozen pytest tests --cov=app --cov-report=term-missing
uv run --frozen ruff check .
uv run --frozen ruff format --check .
uv run --frozen mypy app
```

The example uses committed local placeholders, not real credentials. Substitute values if your Compose `.env` differs. To run only isolated checks without PostgreSQL, use `pytest tests/unit tests/security tests/integration`; that excludes mandatory U02 database verification and cannot establish U02 acceptance. GitHub Actions provisions a PostgreSQL 17 service and runs the complete suite, including migration rollback, schema drift, actual constraints, transaction rollback and concurrent revision updates.

On this Windows host Docker is unavailable. U02 validation instead used EDB's portable PostgreSQL 17.12 archive inside ignored `.cache/u02-postgres`, checked against its published SHA-256, initialized a new cluster, bound only to `127.0.0.1:55432`, and created disposable test databases. The final run used `resume_modifier_owner_test` owned by `u02_owner` with no superuser, database-creation or role-management privileges. It did not read or modify existing PostgreSQL data directories, install a system service or repair WSL. The owned test server is stopped after validation. Test data is synthetic; portable tools/data/password files are ignored and are not deliverables.

References: [SQLAlchemy async sessions](https://docs.sqlalchemy.org/en/20/orm/extensions/asyncio.html), [SQLAlchemy transactions](https://docs.sqlalchemy.org/en/20/orm/session_transaction.html), [Alembic async migration pattern](https://alembic.sqlalchemy.org/en/latest/cookbook.html#using-asyncio-with-alembic), [PostgreSQL Windows downloads](https://www.postgresql.org/download/windows/), [EDB portable archive/checksums](https://www.enterprisedb.com/download-postgresql-binaries).
