# U01 contracts

## Private configuration

`DATABASE_URL` is required, server-only and stored as a secret. Accept PostgreSQL or PostgreSQL+asyncpg URLs only. `APP_ENV` is development/test/production; `API_VERSION` is v1. A positive bounded `DATABASE_CONNECT_TIMEOUT_SECONDS` controls readiness. Positive upload/page/JD limits retain PRD defaults but perform no document processing. `AI_FREE_ONLY` must be true; `AI_FALLBACK_ENABLED` must be false until a later approved gateway exists. Provider keys are optional secrets and unused.

`ALLOWED_ORIGINS` is a comma-separated list of complete HTTP(S) origins, without credentials, queries, fragments, paths or wildcards. Production requires HTTPS. Numeric and missing-field errors identify the setting but must not echo input values.

## Public configuration

Only `NEXT_PUBLIC_API_BASE_URL` is read by the frontend environment adapter. It must be an HTTP(S) API base URL without embedded credentials, query or fragment. It is required at build/startup. Backend/provider environment variables are never forwarded using object spreads or a Next.js `env` mapping.

## API envelope

Every application JSON response has `success`, `data`, `error`, and `meta`. Meta includes a generated UUID `request_id` and `document_revision: null` in U01. Errors use a stable code, a safe message and optional safe details; data is null on failure and error is null on success. `X-Request-ID` matches the envelope. Application responses are not cached. CORS preflight and OpenAPI documentation follow their native protocols.

- `GET /api/v1/health`: 200, data `{status: "ok", service: "ResumeModifier"}`. No database or inference call.
- `GET /api/v1/ready`: 200 with `{status: "ready", checks: {database: "ok"}}`, or 503 with `SERVICE_UNAVAILABLE` and safe `{database: "unavailable"}` details.
- Invalid requests: 422 `INVALID_INPUT`; missing route: 404 `RESOURCE_NOT_FOUND`; unsupported method: 405 `METHOD_NOT_ALLOWED`; uncaught failure: 500 `INTERNAL_ERROR`. No raw framework/driver error details are returned or logged.

The readiness query is `SELECT 1`; connections close after the probe. No data tables, migrations or session persistence are created.

## Client errors

The API client validates envelopes before use. Network, HTTP and malformed-response failures yield safe typed errors; the UI displays an allowlisted message. The root page's connection check tests backend liveness and does not claim document-processing readiness.
