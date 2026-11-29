# U03 Anonymous session management

Authorized 2026-11-29 by “Make U03,” against PRD Unit U03, sections 16/17 and architecture session APIs/configuration. U02 PostgreSQL acceptance passed; Docker/hosted-CI execution remains unverified. This specification makes the assigned PRD scope concrete before implementation.

Implement secure anonymous sessions using 32 cryptographically random bytes encoded as a 43-character URL-safe bearer token. Persist only a SHA-256 hash using the existing unique token_hash column. Reuse U02 async transactions/repositories and U01 safe responses/logging. No new dependencies or database migration is expected: absolute expiry derives from immutable creation time.

Provide POST /api/v1/sessions (create with no cookie; restore with valid cookie), GET /api/v1/sessions/me (restore current metadata/workspace references) and DELETE /api/v1/sessions/me (invalidate/reset via database cascade and clear cookie). No raw token/hash enters JSON/logs. Invalid supplied credentials must not silently create another session: return 401; expired sessions return 410. Both clear the bad cookie so a subsequent explicit POST can create a new session.

Default inactivity TTL 24 hours, absolute TTL 72 hours, configurable positive bounded hours with inactivity <= absolute. Authentication checks status, stored expiry, last activity and creation-based absolute expiry using UTC server time after acquiring a row lock. Activity refresh is capped by absolute expiry and never moves timestamps backward. Request transactions serialize restore/reset and commit before cookie emission; failed handlers roll back. Expired records remain inaccessible; periodic cleanup belongs to U31.

Host-only cookie: HttpOnly, SameSite=Lax, Path=/, explicit bounded Max-Age/Expires, Secure mandatory in production and optionally enabled for development. Configurable safe cookie name; secure prefixes require secure configuration. Authentication middleware gates future private /api/v1 routes, attaches only server-resolved ownership/transaction context, and exempts liveness/readiness plus session creation. Health probes remain database independent as specified in U01.

Enable credentialed CORS only for explicit configured origins and existing GET/POST/DELETE methods. Session/private browser requests with an Origin must match the allowlist. Mutating requests additionally require X-Resume-Client: web (non-secret CSRF marker); cross-site Fetch Metadata is rejected. Missing Origin is permitted for non-browser clients with that header. Reject duplicate credential cookies. Do not trust client session IDs in URLs, bodies or ownership headers.

Return only explicit session timestamps/id and active resume/workflow/JD/mode/state/revision references; no arbitrary ORM serialization or complete document payloads. No frontend session UI, uploads/files, AI, token rotation/recovery, scheduled cleanup, subsequent units or publication. Reset removes current database-owned records; no file storage exists yet.

Acceptance: U03-T01–T09 pass, actual PostgreSQL API/ownership/reset/concurrency/rollback tests pass, actual browser reload restores the same session, secure cookies and CSRF/error/privacy checks pass, U01/U02/U00 regressions and lint/types/coverage pass. Record observed results/limitations and commit U03; stop before U04.
