# Anonymous sessions

U03 adds backend creation, restoration and reset. U04 now adds [private file uploads and reset cleanup](UPLOADS.md). The frontend workspace will integrate these APIs in its assigned unit; the current root page does not create sessions automatically. No AI providers, authentication accounts or scheduled cleanup are enabled.

The server uses Python's cryptographic `secrets.token_urlsafe(32)` generator, stores only a SHA-256 hash of the opaque bearer and resolves ownership from that hash. A session UUID in JSON is an identifier, not a credential. Never place the cookie/token in localStorage, JSON bodies, URLs or application logs. See [Python secrets](https://docs.python.org/3/library/secrets.html) for the randomness API.

| Request | Behavior |
| --- | --- |
| `POST /api/v1/sessions` | No cookie: 201/new session. Valid cookie: 200/same session. |
| `GET /api/v1/sessions/me` | 200/current session timestamps and active workspace references; refreshes activity. |
| `DELETE /api/v1/sessions/me` | 200/reset=true after committed database cascade; invalidates token and clears cookie. |

Responses retain the standard request-ID envelope and `Cache-Control: no-store`. They never include the bearer, token hash or document content. Missing/invalid/duplicate credentials produce 401 `INVALID_SESSION`; expired/inactive sessions produce 410 `SESSION_EXPIRED`. Both clear the cookie. A subsequent explicit creation request can then create a new session. Invalid supplied tokens never silently create a replacement session. A failed database operation returns a safe error without issuing a new bearer.

The HttpOnly, host-only cookie has `Path=/`, `SameSite=Lax`, bounded `Max-Age`/`Expires`, and `Secure` enforced whenever `APP_ENV=production`. Production cannot disable Secure through `SESSION_COOKIE_SECURE=false`. Development can enable Secure explicitly; `__Host-` and `__Secure-` names require secure settings. Cookie deletion uses the same security/path attributes. The attributes use Starlette's [cookie response API](https://starlette.dev/responses/#set-cookie).

Configuration is server-only:

```dotenv
SESSION_INACTIVITY_TTL_HOURS=24
SESSION_ABSOLUTE_TTL_HOURS=72
SESSION_COOKIE_NAME=resume_session
SESSION_COOKIE_SECURE=false
```

TTL values are positive bounded hours; inactivity cannot exceed the absolute limit. Successful requests update activity/idle expiry under a PostgreSQL row lock and cap expiry at creation time plus the absolute TTL. The server checks expiry even when a client retains its cookie. Expired records are inaccessible; periodic record/file cleanup is assigned to U31. U04 reset now queues private originals/exports for deletion after the database cascade; failed physical deletion stays queued for retry.

Browser calls require `credentials: 'include'`. Mutating session/private requests additionally require the non-secret `X-Resume-Client: web` header. An Origin, when present, must exactly match a configured allowed origin; `Sec-Fetch-Site: cross-site` and duplicate Origin/client-marker headers are rejected. Credentialed CORS permits explicit origins and GET/POST/DELETE plus U04 replacement PUT. Browser preflight is handled before authentication. Non-browser clients can omit Origin but still require the marker on writes. This configuration supports same-site frontend/API hosting, including separate localhost ports; cross-site cookie hosting is outside this policy.

Example in a browser on the configured frontend origin:

```javascript
await fetch('http://localhost:8000/api/v1/sessions', {
  method: 'POST', credentials: 'include', headers: {'X-Resume-Client': 'web'}
});
// After reload, the HttpOnly cookie is sent by the browser automatically.
await fetch('http://localhost:8000/api/v1/sessions/me', {credentials: 'include'});
await fetch('http://localhost:8000/api/v1/sessions/me', {
  method: 'DELETE', credentials: 'include', headers: {'X-Resume-Client': 'web'}
});
```

All private `/api/v1/` paths pass through ownership middleware. Health/readiness and initial creation remain public; unsupported methods on the creation path return 405. Documentation/developer paths outside `/api/v1/` are not authenticated by this middleware; production docs remain disabled. Future public API additions must be explicitly reviewed against this boundary.

Later private routes can obtain `session_context(request)` from `app.sessions.context`. It contains the server-resolved record and transaction. `require_owned(owner_id)` rejects a foreign explicit owner; use U02's scoped repositories for resource IDs. Never replace the owner with a query/body/header ID. The middleware commits before setting cookies and rolls back failed handlers. Restore/reset serialize on the same row. Long-running work must move to the later job service rather than hold this request transaction open.

The application owns its lazy Database instance and disposes it during lifespan shutdown. A Database explicitly injected into `create_app` is owned by its caller. No migration occurs on application startup and liveness remains independent of database availability.

For regression tests, use [disposable PostgreSQL setup](PERSISTENCE.md) and run `uv run --frozen pytest tests --cov=app --cov-config=pyproject.toml`. U03 policy tests run without a database; API/expiry/reset/concurrency tests use actual PostgreSQL. Optional native browser verification: start the frontend and API against a disposable migrated database, then run `.venv-u00/Scripts/python.exe scripts/smoke_u03.py` from repository root. It checks actual credentialed CORS, HttpOnly isolation, reload restoration and independent-context reset without recording raw tokens. The helper targets the verified Windows Chrome path.

See the [U03 specification](../specs/units/U03-session-management/spec.md) and [measured report](../specs/units/U03-session-management/test-report.md) for acceptance, changed contracts and limitations. No subsequent unit is authorized automatically.
