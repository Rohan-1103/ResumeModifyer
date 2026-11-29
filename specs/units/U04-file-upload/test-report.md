# U04 test report

Implementation/verification: **2026-11-30** (Asia/Calcutta). Authorization: user's “Start U04,” against PRD Unit U04.

**Final status: PASS for U04 acceptance.** Actual PostgreSQL/private disk/adversarial document/native HTTP checks pass. Docker/Compose runtime and hosted CI remain unverified; no image release, remote push or deployment is claimed. U05 has not started.

## Implementation summary

Added bounded streaming raw PDF/DOCX upload and replacement, opaque private immutable storage, validated file metadata, original digest verification and authenticated current metadata/original retrieval. Format/MIME/signature, byte/page/ZIP expansion limits, encryption/corruption, active content, hostile archive paths, safe XML and external resource boundaries are enforced on the server. User filenames never determine storage paths.

Inspection uses a disposable process with a 512 MiB memory policy, bounded output, deadline/kill behavior and minimal inherited environment. Upload streaming has its own deadline. PyMuPDF and defusedxml are the only new dependencies, both required by the architecture. No document text or native parser errors enter API errors/logs, and no remote resource/inference is requested.

Replacement uses the existing session row lock, expected current resume ID and explicit confirmation when a workflow exists. Database replacement/cascades are atomic; old original/export keys are durably queued and drained after commit. A selected-JD reference survives context invalidation and has a database ownership guard. Failed validation/commit compensates candidate bytes and preserves the current workspace. Delete failures retain retry intent. Session reset now queues physical file cleanup too.

Migration 0002 explicitly models pending parsing with SQL NULL original/working CDM/protected hash. It permits one complete baseline initialization with matching original/working copies and prevents later original/source/upload-metadata mutation. Pending working-document patches fail. No invented empty CDM/hash, U05 parser, editor, AI, scheduler or upload UI was implemented.

## Files created

- `backend/app/api/v1/resumes.py`.
- `backend/app/uploads/__init__.py`, `errors.py`, `storage.py`, `limits.py`, `worker.py`, `inspection.py`, `cleanup.py`, `service.py`.
- `backend/migrations/versions/0002_u04_upload_storage.py`.
- `backend/tests/unit/test_upload_boundaries.py`, `backend/tests/persistence/test_uploads.py`.
- `scripts/smoke_u04.py`, `docs/UPLOADS.md`.
- U04 `spec.md`, `contracts.md`, `plan.md`, `acceptance.md`, `tasks.md`, `test-report.md`, plus retained evidence listed below.

## Files modified / affected contracts

- `backend/app/core/config.py`: private storage, archive limits and upload/inspection deadlines.
- `backend/app/db/models.py`, `repositories.py`: upload metadata, nullable pending parse state, selected JD/ownership, durable file deletions, initialized-only document compare-and-swap.
- `backend/app/sessions/context.py`, `middleware.py`: awaited commit/rollback file effects; existing authentication and safe cookie emission remain intact.
- `backend/app/api/v1/sessions.py`: selected-JD fallback and physical reset cleanup; `backend/app/main.py`: upload router/error boundary, injected storage and explicit replacement CORS headers/method.
- `backend/pyproject.toml`, `uv.lock`: lock the two required libraries, isolate their untyped boundary, and configure thread/greenlet coverage correctly. Existing dependency versions are retained.
- `backend/tests/conftest.py`: synthetic document factories; `tests/persistence/test_migrations.py`, `tests/unit/test_database.py`, `tests/unit/test_session_policy.py`: new schema/head and safe cleanup-effect regressions.
- `backend/Dockerfile`, `docker-compose.yml`, `.env.example`: non-root private persistent storage and explicit server-only limits. `.gitignore` ignores U04 scratch files.
- `README.md`, `docs/DEVELOPMENT.md`, `docs/PERSISTENCE.md`, `docs/SESSIONS.md`: current behavior/commands and unit boundaries. Standard native Windows startup omits reload so Uvicorn retains its subprocess-capable loop.

Frontend source, U00 source/fixtures, earlier unit reports and migration 0001 remain unchanged. U02's schema and U03's transaction/CORS/reset contracts intentionally extend as documented in U04; all relevant regressions were rerun.

## Actual test results

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend isolated unit/security-boundary cases | 95 | 0 | 0 |
| Backend adapter/HTTP integration | 4 | 0 | 0 |
| Backend real PostgreSQL/disk integration, including ownership/security/concurrency | 99 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| Frontend regression | 23 | 0 | 0 |
| U00 document-fidelity regression | 80 | 0 | 0 |
| **Total unique cases** | **306** | **0** | **0** |

U04 adds **72 cases** to the previous 234 (43 isolated and 29 PostgreSQL/disk cases). Security/fidelity cases are not double-counted. The native HTTP smoke is additional verification, not another pytest/Vitest case.

Final backend run: **203 passed in 46.82 seconds**, with the existing one Starlette HTTPX TestClient deprecation warning. Frontend: **23 passed**, Vitest duration **7.46 seconds**. U00: **80 passed in 66.38 seconds**, including its real native document/browser fidelity checks. No mandatory test was skipped or replaced with SQLite. Actual disposable PostgreSQL 17.12 was used with a non-administrator database owner.

Final backend command, from `backend/`, with TEST_DATABASE_URL set to the disposable database and the artifacts parent directory created:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U04-file-upload/artifacts/pytest --cov=app --cov-config=pyproject.toml --cov-report=term-missing --cov-report=json:../specs/units/U04-file-upload/artifacts/backend-coverage.json --junitxml=../specs/units/U04-file-upload/artifacts/backend-tests.xml --tb=short
```

Frontend: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U04-file-upload/artifacts/frontend-tests.xml`. U00, from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U04-file-upload/artifacts/u00-regression --junitxml=specs/units/U04-file-upload/artifacts/u00-regression.xml --tb=short`. Native smoke: `.venv-u00/Scripts/python.exe scripts/smoke_u04.py` against the owned API and isolated database/storage.

## Actual coverage and quality

- Backend statements: **1024/1051 (97.4310%)**; branches **220/242 (90.9091%)**; combined **96.2104%**, exceeding the 80% gate.
- All upload modules, including inspector/resource limits/storage/cleanup/entrypoints: **380/404 statements**, **136/154 branches**, combined **92.4731%**, exceeding the 90% critical-logic gate. The upload transaction service alone has **71/71 statements and 22/22 branches (100%)**.
- Resume API adapter combined coverage **96.8254%**; worker structural validator/entrypoint combined **90.8696%**. No 100% claim is made for every module. Migrations are verified on PostgreSQL rather than included in application coverage; protocol declarations use the framework's normal exclusions. Child inspector processes are exercised for real but their traces are not automatically merged; direct unit calls also measure validator/resource-policy paths.
- Unchanged frontend scope: **51/51 statements (100%)**, **44/44 lines (100%)**, **12/12 functions (100%)**, **34/36 branches (94.4444%)**.
- Ruff check/format: **46 backend Python files pass**; strict mypy: **29 app source files pass**; new HTTP helper separately passes Ruff check/format. Frozen offline environment check passes with **42 installed packages**.
- Static Compose checks confirm private `resume_files` volume, server-only storage/limits and unchanged public-only frontend environment. Docker/Compose runtime was not executed.

Coverage configuration now explicitly includes both thread and greenlet concurrency, following coverage.py's requirement for SQLAlchemy's async bridge. Earlier measurements omitted some lines after greenlet suspension. This unit records a fresh correctly configured run; historical reports retain their originally observed results and are not silently rewritten.

## Acceptance verification

| Gate | Observed result |
| --- | --- |
| U04-T01 valid PDF | PASS: actual structural inspection, pages/digest/size and exact original download on PostgreSQL/private disk; native HTTP reverified with U00 single_01.pdf |
| U04-T02 valid DOCX | PASS: OPC/ZIP/XML validation, exact bytes and explicit null pagination/layout warnings; native HTTP reverified with U00 table_01.docx |
| U04-T03 renamed executable | PASS: MZ bytes cannot pass PDF signature/structure admission; no active record/blob remains |
| U04-T04 size limit | PASS: advertised and chunked overflow fail before oversized persistence; partial bytes removed; slow stream deadline returns 504 |
| U04-T05 empty | PASS: fixed 422 error, no active record or candidate bytes |
| U04-T06 corrupt/protected | PASS: corrupt, encrypted, active and scanned/image-only PDFs rejected; scratch creation/write failures and inspector deadlines clean up |
| U04-T07 decompression bomb | PASS: ratio/expanded bytes/member count bounded; hostile ZIP entries and DTD/entity XML rejected without extraction |
| U04-T08 traversal filename | PASS: sanitized display basename, opaque UUID storage path; escapes/symlinks/junction boundaries do not select an external path |
| U04-T09 replacement | PASS: expected-ID and active-workflow confirmation enforced; old resume/context/export bytes removed after commit; JD record and selection preserved; exactly one active resume remains |
| U04-T10 failed replacement | PASS: invalid candidate cannot replace original metadata/bytes/context; native HTTP checks exact prior bytes after failure |
| U04-T11 ownership | PASS: unauthenticated/foreign-session original requests denied; supplied IDs cannot select another file; no public storage mount/key response |
| U04-T12 storage failure | PASS: failed save/commit leaves no active orphan; new bytes compensated, no success cookie on failed commit; failed compensation deletion queued durably and retried |
| Cleanup/reset/concurrency | PASS: deletion failures retain durable intent, retry succeeds, reset removes originals; two concurrent replacements with one expected ID yield one success/one conflict |
| Original/parse integrity | PASS: pending patches/partial initialization/revision changes rejected; one complete matching original/working/hash baseline allowed; later original/source metadata changes rejected |
| Selected JD security | PASS: cross-owner selected custom JD rejected by PostgreSQL; owned selection survives replacement |
| Migration lifecycle | PASS: head 0002 upgrade/base rollback/reapply, offline SQL and metadata drift checks; pending-original downgrade refused without losing its record |

## Environment and evidence

Python **3.12.14**, PostgreSQL **17.12**, PyMuPDF **1.28.2**, defusedxml **0.7.1**, with previous U01–U03 dependency versions retained. The existing checksum-verified portable PostgreSQL tools were reused. New `resume_modifier_u04_test` database listened only on `127.0.0.1:55432`; final role `u02_owner` has **rolsuper=false, rolcreatedb=false, rolcreaterole=false**; final migration **0002**. File data and fixtures are synthetic. No production data/keys, external AI calls, system PostgreSQL data changes, WSL repairs or system services were used.

Native Uvicorn on loopback accepted synthetic PDF and DOCX, returned matching original bytes/digests, preserved original bytes on failed replacement and denied access after reset. This was rerun against the final code. Raw cookie values were never recorded in evidence. Native scratch storage was isolated under ignored U04 artifacts. Owned API and PostgreSQL processes were stopped and their ports closed after verification.

Retained snapshots: [backend tests](evidence/backend-tests.xml), [backend coverage](evidence/backend-coverage.json), [frontend tests](evidence/frontend-tests.xml), [frontend coverage](evidence/frontend-coverage.json), [U00 regression](evidence/u00-regression.xml), [native HTTP](evidence/http-smoke.json), [database environment](evidence/postgres.json). All counts/coverage come from actual completed runs; no credentials/connection URLs appear in environment snapshots.

## Corrections, limitations and technical debt

An early full run lacked the parent directory for pytest's explicit basetemp and failed fixture setup; creating it resolved the test-environment error. A hostile ZIP test initially encountered Windows normalization of archive names; raw original-name validation and a raw-byte fixture now cover that boundary. Coverage greenlet configuration was corrected. A partial inspector scratch-write cleanup gap was fixed and tested before the final passing run.

No U04 implementation blocker remains. Docker images/Compose volume startup, POSIX production runtime and hosted CI are unobserved on this Windows host. Definitions and static checks are provided; no successful container/hosted run is claimed. Existing frontend build was not repeated because its source/dependencies did not change; regression tests pass.

Successful upload is **structural admission only**, with LAYOUT_REVIEW_REQUIRED. Scans, image-only/blank-page PDFs and active documents are conservatively unsupported. DOCX's declared/manual page counts cannot establish actual pagination; DOCX_PAGE_COUNT_UNVERIFIED remains until rendering. No U05 CDM parser, reconstruction, editing, AI or upload UI is included.

Database/filesystem crash atomicity is not claimed. If a process dies before metadata commit, deletion of a partial file fails, or database and filesystem fail together, unreachable private candidate/scratch files can remain. Old committed-file deletion intent is durable; failed compensating deletion is queued when the database is available. The explicit operator command attempts one batch of up to 100 keys; periodic expiry/orphan reconciliation remains U31. Future lifecycle deletion must enqueue physical files before direct repository/database cascades. A resource-limited worker is not a full OS sandbox or malware scanner. Keep parser dependencies patched and deploy appropriate private filesystem ACLs. Native Windows reload/multi-worker loop support is outside the documented normal single-process command. Existing ESLint/Starlette deprecation debt is unchanged.

## Delivery and unit boundary

Branch: `feat/U04-file-upload`. Commit subject: `feat(U04): add private resume upload and atomic replacement` (resolve hash from local history). U04 acceptance passes. No remote push/deployment or U05 implementation. Stop and await the user's next explicit unit assignment.
