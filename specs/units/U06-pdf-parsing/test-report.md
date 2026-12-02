# U06 test report

Implementation and final verification: **2026-11-30, Asia/Calcutta**. Authorization: “The implementation is done till U05, continue with U06”, against PRD Unit U06/section 8.1, architecture, constitution and U00/U04/U05 contracts.

**Status: PASS for U06 acceptance.** PDF extraction and the bounded internal service are implemented and tested. No mandatory test fails or skips. U07 has not started. Docker/POSIX/hosted CI execution remains unverified.

## Implemented functionality

Added a deterministic production PDF-to-CDM 1.0 producer using PyMuPDF and pdfplumber. Retains exact decoded text and inline whitespace, styles/fonts/colors/weight/italics, geometric alignment estimates, page geometry/rotation, inferred columns/content extents, safe links, original runs inside simple ruled tables, image identity metadata, source evidence and stable IDs. Keeps all sections unknown and protected for U09. SHA-256 and UUID bind output to unchanged source bytes; CDM validation/canonical round trip use U05 without schema changes.

Structured results distinguish parsed, review, OCR-required, invalid and rejected outcomes. Hidden/invisible/transparent/white text is retained and flagged for review. Damaged Unicode maps produce replacement glyphs, an encoding warning and measured usable-character confidence. Complex/overlapping/rotated/multicolumn layouts, unsupported tables/assets, and graphics have explicit warning paths; nothing is silently replaced by a template. Mixed scanned/text PDFs return no partial CDM.

The async internal adapter uses a disposable memory-capped subprocess, fixed timeout, bounded bytes/characters/lines/pages/output, sanitized results, credential-free child environment and private temporary files. Reuses U04 structural security inspection and memory caps. Timeout, output overflow and cancellation reap the child before cleanup, including cancellation between OS launch and handle return. The returned CDM is independently checked for source identity/hash/revision. No external URL fetch, AI request, public endpoint, migration, automatic baseline initialization or durable job orchestration was added.

Actual parser output initializes an owned pending resume through U05's original-baseline adapter in real PostgreSQL; wrong ownership/repeated initialization remain denied. Existing stale-revision/concurrency/source-binding/immutability regressions all pass.

## Files created

- `backend/app/parsing/__init__.py`, `contracts.py`, `pdf.py`, `service.py`, `worker.py`.
- `backend/tests/unit/test_pdf_parser.py`, `test_pdf_edge_cases.py`, `test_pdf_boundaries.py`.
- `backend/tests/integration/test_pdf_service.py`, `test_pdf_fixtures.py`.
- `backend/tests/persistence/test_pdf_initialization.py`.
- `docs/PDF-PARSING.md`.
- `specs/units/U06-pdf-parsing/spec.md`, `plan.md`, `contracts.md`, `acceptance.md`, `tasks.md`, this report and the six evidence snapshots plus evidence README.

## Files modified

- `backend/pyproject.toml`, `backend/uv.lock`: required pdfplumber direct dependency, locked at **0.11.11**, with eight newly installed packages including its transitives. No existing package versions were changed. `uv sync --frozen --offline` checks 50 installed packages successfully.
- `.gitignore`: excludes U06 scratch files.
- `README.md`, `docs/DEVELOPMENT.md`: current stage and parser usage/boundaries.

Existing API, CDM, database, upload/session code, migrations, frontend source, U00 implementation/fixtures and prior unit reports are unchanged. No production/user resume fixtures or provider secrets are introduced.

## Actual execution results

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend unit/adversarial | 240 | 0 | 0 |
| Backend HTTP/adapter/native parser/fidelity integration | 26 | 0 | 0 |
| Backend real PostgreSQL | 115 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| **Backend total** | **386** | **0** | **0** |
| Frontend regression | 23 | 0 | 0 |
| U00 native document fidelity regression | 80 | 0 | 0 |
| **Unique total** | **489** | **0** | **0** |

U06 adds **84** cases to U05's 405: 61 isolated, 22 integration (including 15 independent existing PDF fixtures) and one real parser/PostgreSQL initialization case. Cases are not double-counted. Final backend: **386 passed in 61.42 seconds**; frontend **23 in 9.48 seconds**; U00 **80 in 53.62 seconds**. The existing Starlette HTTPX TestClient deprecation warning remains. No provider mocks are needed because this unit performs no inference.

Final backend command, from backend/, with TEST_DATABASE_URL set to the dedicated disposable U06 database:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U06-pdf-parsing/artifacts/backend-final --cov=app --cov-report=term-missing --cov-report=json:../specs/units/U06-pdf-parsing/artifacts/backend-coverage.json --junitxml=../specs/units/U06-pdf-parsing/artifacts/backend-tests.xml --tb=short
```

Frontend: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U06-pdf-parsing/artifacts/frontend-tests.xml`. U00, from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U06-pdf-parsing/artifacts/u00-native --junitxml=specs/units/U06-pdf-parsing/artifacts/u00-regression.xml --tb=short`.

## Coverage and static checks

- Backend statements **1965/2010 = 97.7612%**; branches **547/586 = 93.3447%**; combined **96.7643%**, above 80%.
- Parser package statements **354/357**, branches **120/124**, combined **98.5447%**, above the 90% critical-logic gate. PDF producer alone measures **98.5380%** combined; service and result-contract modules measure **100%**. Worker is **95.1220%** in direct Python coverage; actual process execution also passes.
- Protected projection/baseline and initialization modules remain at **100%** measured statements/branches.
- Frontend measured scope: **51/51 statements, 44/44 lines, 12/12 functions**, **34/36 branches = 94.4444%**.
- Ruff lint and format pass for **66 Python files**; strict mypy passes **40 app source files**. Frozen offline dependency sync passes. `git diff --check` passes.

## Acceptance verification

| Gate | Actual evidence |
| --- | --- |
| U06-T01 single column | Exact decoded text/spacing, validated source-bound CDM, stable IDs and canonical round trip |
| U06-T02 multiple pages | Both pages processed, ordered blocks and page metrics, verified page count |
| U06-T03 two columns | Left column before right, header/footer order; overlap/interior crossing/third column warnings retain content |
| U06-T04 inline styles | Source bold/italic/color/font-size retained in run style references |
| U06-T05 hyperlinks | Only linked characters receive safe URL; destination never fetched; unsafe/internal links warn |
| U06-T06 tables | Simple ruled rectangular cells contain original source runs exactly once; unsupported grids/cross-cell content fall back explicitly |
| U06-T07 scan | Native blank/image-only/mixed detection returns OCR-required and no partial CDM |
| U06-T08 encrypted | Actual encrypted PDF returns fixed ENCRYPTED_PDF, requiring an unlocked copy |
| U06-T09 hidden text | Actual render mode 3/zero opacity/white text retained with HIDDEN_TEXT review reason |
| U06-T10 bad encoding | Real embedded font with damaged ToUnicode map yields replacement glyph, FONT_ENCODING and zero usable-character confidence |
| U06-T11 malformed PDF | Invalid signatures/structure and native failures return controlled fixed errors without content leakage |
| U06-T12 page limits | Direct and real worker paths reject excessive pages; byte/line/document-wide character/output budgets tested |
| Process/security | Actual memory-capped worker, timeout/cancellation cleanup; controlled launch-race/output/missing-binary/env-isolation tests |
| Document fidelity | Fifteen independent U00 PDF fixtures preserve expected visible decoded text; all 80 existing native fidelity cases pass |
| Integrity/persistence | Real parser output stored as original/working through U05; source hash/UUID/revision protected; ownership/repeated/stale/concurrent/rollback regressions pass |

## Environment and corrections

Python **3.12.14**, PostgreSQL **17.12**. Reused the existing verified portable PostgreSQL tools in workspace cache. Created **resume_modifier_u06_test** with new dedicated **u06_owner**, explicitly **not superuser**, **no createdb/createrole**; only loopback **127.0.0.1:55432**; migration remains **0002**. No existing application/test-role password was changed. Cluster stopped cleanly after final verification; no system service, system data directory, production database or WSL repair was used.

Initial sandbox execution could not use the host pytest temp location and stalled on native temporary-file handling. Final tests ran natively with workspace-local basetemp and explicit permission escalation. This is an execution-host limitation, not an omitted test. The dependency download needed network escalation; installation and frozen offline sync succeeded. No automatic-approval rejection remains.

A test originally simulated encoding damage after extraction; a stronger real damaged-font PDF exposed PyMuPDF's default CID-for-unknown-Unicode behavior. The implementation now disables that flag and the actual fixture passes. A header/footer fixture was widened to actually cross the column gutter. Existing U00 graphic_02's generator adds visible “Rotated” outside its old expected-text manifest; the new independent regression explicitly includes that known literal instead of dropping it or altering historical fixtures. Final review also hardened cancellation during process launch and added its regression case; all backend checks were rerun after the code change.

## Limitations and unit boundary

No U06 acceptance blocker remains. Extraction is not reconstruction/export fidelity. Clear midpoint two-column layouts and rectangular ruled tables are the supported structural subset. Complex gutters/sidebars/merged/borderless tables/RTL/vertical text/vector graphics need review; no universal PDF reading-order claim. Borderless/undetected table text survives as paragraphs without a guaranteed table interpretation. White text can be visible on a colored background, so its warning is conservative; occluded text and every incorrect font map cannot be detected. Invalid controls explicitly become replacement glyphs. Confidence measures decoding only, not semantic correctness or rendering accuracy.

Images retain identity/dimensions/geometry for supported encodings; binaries and vector paths are not separately persisted. Source margins/alignment are geometry estimates, not original authoring settings. CDM schema remains unchanged; detailed parser reasons live in the result and callers must retain/check them. Worker resource caps are not an OS filesystem/network sandbox. Cleanup permission failures return parser-unavailable; existing U04 filesystem crash/orphan limitations remain applicable.

U04 uploads still stay pending and still reject scans. U06 exposes no public parse route and does not initialize uploads automatically. OCR belongs to U08, semantic section classification to U09, reconstruction to U10 and durable workflow integration to later units. No frontend rebuild was warranted by unchanged frontend source; its regression suite passed. Docker/Compose, POSIX execution, arbitrary-document reconstruction and hosted CI remain unobserved on this Windows host.

Evidence: [backend tests](evidence/backend-tests.xml), [backend coverage](evidence/backend-coverage.json), [frontend tests](evidence/frontend-tests.xml), [frontend coverage](evidence/frontend-coverage.json), [U00 regression](evidence/u00-regression.xml), [PostgreSQL environment](evidence/postgres.json). Full producer/service boundaries: [contracts](contracts.md).

Local branch: **codex/u06-pdf-parsing**. Changes are left reviewable in the workspace; no commit/push/deployment is claimed. Stop before U07 and await a new explicit assignment.
