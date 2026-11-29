# U05 test report

Implementation/verification: **2026-11-30** (Asia/Calcutta). Authorization: user's “Implement U05,” against PRD Unit U05/section 7.

**Final status: PASS for U05 acceptance.** Shared producer contracts, immutability, canonical serialization and actual PostgreSQL initialization checks pass. Docker/hosted-CI execution remains unverified. U06/U07 production parsers have not started.

## Implementation summary

Created the production schema version 1.0 in parser-independent app.cdm: pages/margins/columns/styles, sections, paragraphs/runs/links, nested tables/spans/lists, image asset metadata, page/section boundaries, skill categories, evidence/source locations, confidence and protection/layout warnings. The style registry keeps its JSON object shape while using a defensive read-only mapping internally; every model/child collection is frozen or tuple-based.

Added global ID/reference checks, geometry/grid constraints, strict finite numeric and safe hyperlink validation, explicit unknown-version rejection and bounded untrusted JSON loading. Canonical UTF-8 preserves text/Unicode/array order, sorts object keys and normalizes equivalent signed-zero/color spellings. Copies revalidate; detached JSON dumps cannot mutate the original. Exported an exact tested JSON Schema and separate hand-authored PDF/DOCX producer examples.

Added frozen original baselines, complete/protected-content digests, deterministic source-location IDs and expected-revision advancement without content edits. Mandatory section protection is derived server-side; client false flags cannot unlock protected section types. Protected projection retains exact content/link/image identity and structure while allowing later engines to validate style-only changes independently.

Added an internal one-time U04 pending-upload initializer. It validates UUID/revision, active ownership, immutable source format/fingerprint and known PDF page count, then conditionally stores independently allocated original/working JSONB snapshots and a computed protected digest. No internal commit occurs. Repeated/concurrent/late initialization cannot replace a baseline; caller rollback restores pending state. No new public endpoint, migration, dependency, parser, renderer, AI operation or editing workflow.

## Files created

- `backend/app/cdm/__init__.py`, `models.py`, `validation.py`, `codec.py`, `baseline.py`, `persistence.py`.
- `backend/tests/unit/test_cdm.py`, `test_cdm_integrity.py`; `backend/tests/persistence/test_cdm_initialization.py`.
- `backend/tests/fixtures/cdm/pdf.json`, `docx.json`: independent synthetic producer contracts, not extraction results.
- `docs/CDM.md`.
- U05 `spec.md`, `contracts.md`, `acceptance.md`, `plan.md`, `tasks.md`, `test-report.md`, `contracts/cdm-1.0.schema.json` and measured evidence snapshots below.

## Files modified / contract impact

Root `.gitignore` ignores U05 scratch artifacts. Root `README.md`, `docs/DEVELOPMENT.md` and `docs/PERSISTENCE.md` explain the new model/initialization boundary and upcoming parser units.

Existing production modules, API/upload/session/persistence code, migrations, dependency manifests/locks, frontend source, U00 source/fixtures and previous unit reports are unchanged. The initializer uses U04 migration 0002's existing one-time null-to-baseline contract; no low-level repository is promoted into an edit/approval API. The U00 prototype is not silently migrated into schema 1.0.

## Actual test execution

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend isolated unit/adversarial cases | 179 | 0 | 0 |
| Backend adapter/HTTP integration | 4 | 0 | 0 |
| Backend real PostgreSQL integration, including initialization/security/concurrency | 114 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| Frontend regression | 23 | 0 | 0 |
| U00 document-fidelity regression | 80 | 0 | 0 |
| **Total unique cases** | **405** | **0** | **0** |

U05 adds **99 cases** to the previous 306: **84 isolated and 15 actual PostgreSQL cases**. Security/fidelity cases are not double-counted. Final backend: **302 passed in 70.88 seconds**, with the existing one Starlette HTTPX TestClient deprecation warning. Frontend: **23 passed**, Vitest duration **9.31 seconds**. U00: **80 passed in 44.60 seconds**, including its real native document/browser fidelity checks. No mandatory test was skipped or replaced by SQLite.

Final backend command, from `backend/`, with TEST_DATABASE_URL set to the disposable database and artifacts parent directory created:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U05-canonical-document-model/artifacts/pytest --cov=app --cov-config=pyproject.toml --cov-report=term-missing --cov-report=json:../specs/units/U05-canonical-document-model/artifacts/backend-coverage.json --junitxml=../specs/units/U05-canonical-document-model/artifacts/backend-tests.xml --tb=short
```

Frontend: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U05-canonical-document-model/artifacts/frontend-tests.xml`. U00, from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U05-canonical-document-model/artifacts/u00-regression --junitxml=specs/units/U05-canonical-document-model/artifacts/u00-regression.xml --tb=short`.

## Actual coverage and quality

- Backend statements **1609/1653 (97.3382%)**; branches **423/462 (91.5584%)**; combined **96.0757%**, exceeding the configured 80% threshold.
- CDM package statements **585/602** and branches **203/220**; combined **95.8637%**, exceeding the 90% critical-logic gate. No 100% claim is made for every validator/error branch.
- Baseline/revision/source-ID/protected-content module: **71/71 statements and 24/24 branches (100%)**. Internal initializer: **23/23 statements and 10/10 branches (100%)**. Database trigger immutability is behaviorally tested against PostgreSQL, not included in Python migration coverage.
- Unchanged frontend measured scope: **51/51 statements (100%)**, **44/44 lines (100%)**, **12/12 functions (100%)**, **34/36 branches (94.4444%)**.
- Ruff check/format pass for **55 backend Python files**; strict mypy passes **35 app source files**. `uv sync --frozen --offline` passes with **42 installed packages**; manifests and locks unchanged.
- The exported JSON Schema exactly equals Document.model_json_schema(); both independent example documents validate and canonical-round-trip. Cross-reference/table/protection rules additionally require Python validation; JSON Schema alone is not advertised as the entire security boundary.

## Acceptance verification

| Gate | Observed result |
| --- | --- |
| U05-T01 valid CDM | PASS: separate PDF and DOCX producer fixtures use the same schema with independent source-location contracts; no parser imports required |
| U05-T02 missing fields | PASS: required version/identity/source/revision/layout/styles/sections rejected with sanitized issue metadata |
| U05-T03 duplicate IDs | PASS: duplicate sections and nested global node IDs rejected |
| U05-T04 style reference | PASS: missing default/section/block/run/cell style references rejected |
| U05-T05 page dimensions | PASS: nonpositive/contradictory size/orientation/margins/column/source geometry rejected; contiguous page numbering enforced |
| U05-T06 nested tables | PASS: nested tables, row spans, cells, ordered lists and all block kinds preserve their wire structure; holes/overlap/out-of-grid spans rejected |
| U05-T07 Unicode | PASS: accented/decomposed characters, Hindi, Chinese, RTL Arabic, emoji and exact tabs/newlines/whitespace survive canonical round trips |
| U05-T08 JSON round trip | PASS: equivalent repeated canonical text and baseline digests; style-map insertion order does not affect bytes; signed-zero spelling normalized |
| U05-T09 version | PASS: unknown versions/numeric/null/prototype u00-1 explicitly return UNSUPPORTED_SCHEMA_VERSION; no guessed migration |
| U05-T10 immutable baseline | PASS: top-level/nested/style-map assignment blocked, mutable input/output detached, unsafe copies revalidated; actual database original/hash/source metadata changes rejected |
| Protection/revisions | PASS: exact protected text/link/table/list/image/break changes alter protected digest; style/display formatting and split adjacent link runs preserve it; additional skill locks strengthen protection; stale revisions rejected |
| References/provenance | PASS: dangling assets/evidence/anchors/sections/columns/warnings/locks rejected; PDF/DOCX source-location contracts and forward section boundaries enforced |
| Untrusted boundaries | PASS: duplicate JSON keys, nonfinite constants, unsafe URLs, unordered/generator values, invalid Unicode, byte/node/depth/wire-escaping overflows rejected without document text/context leakage |
| PostgreSQL initialization | PASS: owned PDF/DOCX source binding, inactive/wrong-owner/mismatched source denial, repeat/concurrent single winner, rollback and retained baseline integrity |
| Existing API compatibility | PASS: existing current-resume metadata reports initialized status after internal initialization without returning CDM contents |

## Environment and retained evidence

Python **3.12.14**, PostgreSQL **17.12**, and unchanged U04/U03 dependency locks. Reused the existing checksum-verified portable PostgreSQL tools inside ignored workspace cache. A new `resume_modifier_u05_test` database listened only on `127.0.0.1:55432`, owned by `u02_owner` with **rolsuper=false, rolcreatedb=false, rolcreaterole=false**. Migration head stays **0002**. The owned cluster was stopped cleanly and its port closed after verification.

Fixtures are synthetic and hand-authored. Initialization tests bind them to synthetic upload fingerprints; they do not assert actual PDF/DOCX text extraction. No real personal data, provider credentials, external AI requests, new system services, system PostgreSQL data changes or WSL repair. U00 fidelity checks remain separate regression evidence and do not establish production-parser support.

Retained snapshots: [backend tests](evidence/backend-tests.xml), [backend coverage](evidence/backend-coverage.json), [frontend tests](evidence/frontend-tests.xml), [frontend coverage](evidence/frontend-coverage.json), [U00 regression](evidence/u00-regression.xml), [database environment](evidence/postgres.json). Machine contract: [CDM JSON Schema](contracts/cdm-1.0.schema.json). Environment snapshots exclude passwords/connection URLs; framework XML retains generated paths/timestamps. User-facing dates use Asia/Calcutta.

## Corrections, limitations and technical debt

The loader's budget check was moved ahead of root-object shape rejection so over-deep JSON is consistently classified as a resource limit. Resource preflight bounds broad collections before allocating a traversal stack, and canonical wire size includes escaping overhead. Working/original initialization payloads are allocated independently to avoid ORM identity-map aliasing. Source-ID generation excludes confidence metadata. All final tests/quality checks pass after these changes.

No U05 implementation blocker remains. This unit does not implement PDF/DOCX parsing, factual extraction, section classification, reconstruction, editing, AI, approval or modification-mode enforcement. Schema validity/provenance labels are not proof of factual correctness or authoritative user confirmation. There is no new public CDM write endpoint; trusted lifecycle/patch services must enforce authorization before persistence. U04 uploads remain pending until the later parser units invoke the initializer.

The immutable Python value model does not prevent deliberate reflection/unsafe trusted-code bypasses; codecs and initialization revalidate, while PostgreSQL prevents replacing an initialized original. Canonical JSON is Python-defined, not a cross-language RFC 8785 claim. Confidence/provenance fields and synthetic examples are contract data, not measured extraction accuracy. Image assets are metadata references; asset extraction/storage/rendering is deferred. Unsupported/unassessed layouts and unverified DOCX pagination remain explicit warnings, not silently supported output.

Docker/Compose runtime, POSIX deployment and hosted CI remain unobserved on this Windows host. No source/configuration change required a frontend rebuild or new native/browser workflow; its regression suite passed. Existing U04 filesystem crash/orphan cleanup limitations and earlier deprecation debt remain documented in their reports. No new dependencies, hidden compatibility conversion or migration debt introduced.

## Delivery and unit boundary

Branch: `feat/U05-canonical-document-model`. Commit subject: `feat(U05): add validated canonical document model` (resolve hash from local history). U05 acceptance passes. No remote push/deployment or U06/U07 production-parser implementation. Stop and await the next explicit unit assignment.
