# U01 Repository and application foundation

Authorized 2026-11-29 by the user's instruction “Go ahead with U01,” against the U01 specification in the supplied PRD. This document makes its implementation contracts concrete without expanding the assigned unit.

## Objective and dependencies

Establish reproducible Next.js/TypeScript and FastAPI development environments, following the project constitution and architecture. U00 is implemented and tested; its limited document support boundary remains unchanged.

## Requirements

- Initialize a Next.js App Router application with TypeScript, Tailwind, shadcn/ui conventions and a minimal root component. Install only the UI/configuration/testing dependencies used by U01; later editor/state/AI libraries wait for their units.
- Initialize a FastAPI modular application with validated environment settings, JSON logs, safe standard error responses and configurable CORS.
- Expose `/api/v1/health` as process liveness and `/api/v1/ready` as a bounded real PostgreSQL connectivity probe. A failed database must return HTTP 503 without credentials or driver details. No schema, ORM or migrations are implemented in U01.
- Require a valid server-only PostgreSQL URL, validate positive numeric settings, permit only explicit browser origins, and fail closed on paid-inference/fallback configuration. No provider is enabled by this foundation.
- Expose only an explicitly selected public API URL to the frontend. Reject invalid public configuration without echoing its value. Server credentials must not appear in public bundles or rendered HTML.
- Add frozen dependency lockfiles, developer commands, Dockerfiles/Compose, safe example environments and GitHub Actions for lint/type/test/build checks.
- Test all U01-T01–T08 scenarios before or alongside implementation, plus relevant failure/security/integration paths. Preserve the U00 experiment unchanged.

## Inputs, outputs and contracts

Inputs are environment variables and health/readiness requests. Outputs are validated private/public settings, public application HTML and the documented API envelopes. See `contracts.md`.

## Non-functional and security requirements

No document uploads, sessions, real personal data, API keys or hosted AI calls. Never log request bodies, query strings, database URLs, raw exceptions or configuration values. Logs use an allowlist of event/level/request ID/method/status/duration. Generate request IDs server-side. Do not trust incoming correlation IDs. Startup validation hides input values.

## Out of scope

U02 database schema/persistence; U03 sessions; uploads, document reconstruction, scoring, proposals, authentication and the U25 workspace. The root page must not pretend these features work. No publishing or remote Git push.

## Tests, acceptance and definition of done

See `acceptance.md` and `tasks.md`. All mandatory tests must pass, measured backend coverage must reach 80%, frontend business logic coverage 80%, lint/type/build checks must pass, evidence and limitations must be recorded, and changes committed under U01. Record unavailable Docker/hosted-CI execution honestly. Stop before U02.
