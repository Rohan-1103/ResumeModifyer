# U01 acceptance

| ID | Required scenario | Assertion |
| --- | --- | --- |
| U01-T01 | Valid configuration | Server settings initialize with private URL and correct numeric types |
| U01-T02 | Missing required configuration | Startup fails with a clear setting name, without echoing inputs |
| U01-T03 | Invalid numeric setting | Validation fails; zero/negative/nonnumeric/over-limit inputs tested |
| U01-T04 | Health endpoint | 200 with standard envelope, generated correlation ID and no dependency probe |
| U01-T05 | Database unavailable | Readiness returns 503 and safe unavailable status; no driver/URL details |
| U01-T06 | Frontend root | Renders, keyboard-accessible connection button works, loading/success/failure states tested |
| U01-T07 | API errors | HTTP/validation/unexpected/network/malformed-envelope errors are normalized safely |
| U01-T08 | Production secrets | Only public configuration is exported; production client assets/HTML exclude seeded server-secret canaries |

Additional checks: real probe lifecycle/timeout/connection close, exact CORS origins, production origin rules, free-only flags, safe structured logging, spoofed request IDs, API startup/smoke commands, immutable lockfile installs, frontend production build and CI command parity.

Record actual coverage and run all mandatory applicable checks. A Docker definition can be statically inspected when no engine exists, but that is not a successful image build or Compose smoke test. Likewise local CI-equivalent checks do not claim a hosted GitHub Actions run. These limitations must be explicit in the completion report. No U02 implementation.
