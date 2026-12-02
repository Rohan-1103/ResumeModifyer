# U07 test report

Implementation and verification: **2026-11-30, Asia/Calcutta**. Authorization: user's “Now complete the U07”, against PRD Unit U07/section 8.2, architecture, constitution and U04/U05/U06 contracts.

**Final status: PASS for U07 acceptance.** All mandatory tests pass, with no skipped cases. Native DOCX extraction is implemented; U08 is not started. Docker/POSIX/hosted CI remain unverified.

## Implementation

Added a deterministic python-docx/OOXML producer for existing CDM 1.0. Preserves active paragraphs and run boundaries, Unicode/whitespace/tabs/breaks, supported inherited and direct formatting, theme fonts, paragraph spacing/alignment/indentation, ordered/nested table cells and ordinary spans/merges, nested numbering with starts/continuation, native section settings, header/footer variants/inheritance and safe hyperlinks. Body sections remain unknown/protected until U09. Native header sections are protected; footers remain unknown/protected. Source SHA-256/UUID/revision and exact part/element-child paths bind the model to unchanged original bytes.

Hidden/style-hidden, deleted and move-from text is excluded from active content. Inserted/move-to text and cached visible field results are retained. External relationships are never fetched; fields and embedded content are never executed. Unsupported drawings/text boxes, links, numbering, table/style details and structures have explicit warning paths. Supported textbox text survives; unsupported symbol encoding uses an explicit replacement glyph rather than guessed content. No generic template/font is silently substituted.

Reused U04 archive/CRC/path/expansion/relationship validation through a byte-based helper, followed by defusedxml checks for all XML content types before python-docx loads the package. DTDs/entities, active objects, unsafe relationships and unsafe header/footer field instructions are rejected. XML node/depth, archive, text/paragraph, CDM, process memory/time/output and source-identity limits are enforced.

Added parse_docx to the existing U06 bounded worker lifecycle while preserving parse_pdf's public contract. Both share private temporary files, credential-free environment, source checks, timeout/cancellation reaping and bounded output. No public parse endpoint, automatic baseline initialization, database migration, AI, OCR, reconstruction or export was added. Real DOCX parser output initializes an owned pending resume through U05 in PostgreSQL, with wrong-owner/repeated initialization denied. Existing stale/concurrent/rollback/source-protection regressions pass.

DOCX page data is an ordered set of native section paper-layout blueprints with unverified pagination, not measured rendered pages. Frozen result sidecars bind header/footer variants, section settings and numbering formats to CDM IDs. The CDM schema and its exported JSON Schema remain unchanged. Original package bytes remain authoritative for later native patching; the parser never saves/repackages them.

## Files created for U07

- `backend/app/parsing/docx.py`, `docx_styles.py`, `docx_contracts.py`.
- `backend/tests/unit/test_docx_parser.py`, `test_docx_edges.py`, `test_docx_boundaries.py`.
- `backend/tests/integration/test_docx_service.py`.
- `backend/tests/persistence/test_docx_initialization.py`.
- `docs/DOCX-PARSING.md`.
- `specs/units/U07-docx-parsing/spec.md`, `plan.md`, `contracts.md`, `acceptance.md`, `tasks.md`, this report, six evidence snapshots and evidence README.

## Files modified for U07

- `backend/app/parsing/service.py`, `worker.py`: shared lifecycle and explicit DOCX dispatch; legacy PDF entry points/default behavior retained.
- `backend/app/uploads/worker.py`: expose the existing DOCX validation as inspect_docx_bytes; the original path API delegates without weakening policy.
- `backend/app/uploads/storage.py`: narrowly fix the upload-open cancellation race found by mandatory regression testing, described below.
- `backend/tests/conftest.py`: synthetic native DOCX/archive-edit fixture helpers.
- `backend/tests/unit/test_upload_boundaries.py`: deterministic file-open cancellation/resource-cleanup regression.
- `backend/pyproject.toml`, `backend/uv.lock`: required python-docx **1.2.0** direct dependency and lxml **6.2.1** transitive dependency. No existing locked versions changed. Frozen offline sync checks **52 installed packages**.
- `.gitignore`: U07 scratch exclusion.
- `README.md`, `docs/DEVELOPMENT.md`, `docs/CDM.md`, `docs/PERSISTENCE.md`: parser stage/usage and unchanged initialization boundary.

The workspace already contained uncommitted U06 files; they were retained. Git's diff against HEAD includes those earlier changes, while this report identifies U07-specific work. Existing CDM schemas, repositories/migrations, frontend source, U00 source/fixtures and prior unit reports are unchanged. Original PDF producer code is unchanged.

## Actual final tests

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend unit/adversarial | 298 | 0 | 0 |
| Backend HTTP/adapter/native/fidelity integration | 34 | 0 | 0 |
| Backend real PostgreSQL | 116 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| **Backend total** | **453** | **0** | **0** |
| Frontend regression | 23 | 0 | 0 |
| U00 native document-fidelity regression | 80 | 0 | 0 |
| **Unique total** | **556** | **0** | **0** |

U07 adds **67 cases** beyond U06's 489: 58 unit/adversarial (including the upload race), eight integration (three native-worker cases and five independent U00 DOCX fixtures), and one actual DOCX/PostgreSQL baseline initialization case. Cases are not double-counted. Final backend: **453 passed in 107.38 seconds**; frontend **23 in 4.68 seconds**; U00 **80 in 60.28 seconds**. Existing Starlette HTTPX TestClient deprecation warning remains. No AI/provider requests or production fixtures/keys are used.

Final backend command from backend/, with TEST_DATABASE_URL set to the isolated database:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U07-docx-parsing/artifacts/backend-verified --cov=app --cov-report=term-missing --cov-report=json:../specs/units/U07-docx-parsing/artifacts/backend-coverage.json --junitxml=../specs/units/U07-docx-parsing/artifacts/backend-tests.xml --tb=short
```

Frontend: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U07-docx-parsing/artifacts/frontend-tests.xml`. U00, from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U07-docx-parsing/artifacts/u00 --junitxml=specs/units/U07-docx-parsing/artifacts/u00-regression.xml --tb=short`.

## Actual coverage and checks

- Backend statements **2527/2605 = 97.0058%**, branches **757/822 = 92.0925%**, combined **95.8273%**, above 80%.
- U07 DOCX modules: statements **535/568**, branches **206/232**, combined **92.6250%**, above 90%.
- DOCX producer individually **90.7285%** combined; inherited-style resolver **97.6190%**; result contracts **100%**. Shared process service **100%** measured statements/branches. Native subprocess behavior is independently exercised, not presented as complete subprocess code coverage.
- Existing PDF producer **98.5380%**; protected baseline/projection and initializer modules remain **100%** measured statements/branches.
- Frontend measured scope: statements **51/51**, lines **44/44**, functions **12/12**, branches **34/36 = 94.4444%**.
- Ruff lint/format pass for **74 Python files**; strict mypy passes **43 app files**. `uv sync --frozen --offline` and `git diff --check` pass.

## Acceptance

| Gate | Verified behavior |
| --- | --- |
| U07-T01 basic DOCX | All active/empty paragraphs, exact Unicode/whitespace and order; valid canonical round trip, deterministic IDs and original source-path resolution |
| U07-T02 mixed formatting | Separate runs, bold/italic/underline, inherited/direct overrides, style toggles, color/size and source/theme fonts |
| U07-T03 table resume | Ordered rows/cells, nested table and ordinary vertical/horizontal span representation; unsupported grids retain ordered text with warnings |
| U07-T04 lists | Numbered/bulleted grouping, nested levels, explicit starts/overrides and continuation; source format/marker sidecars validated |
| U07-T05 headers/footers | Original part text, first/default/even bindings, enabled flags, inheritance and shared definitions emitted once |
| U07-T06 native sections | Section width/margins/columns, break kind and source settings retained with explicitly unverified pagination |
| U07-T07 hyperlinks | Original safe external target attached to active source runs; never fetched; unsafe/internal/unresolved targets warn without dropping visible text |
| U07-T08 visibility/revisions | Hidden/style-hidden, deletions and move-from excluded; inserted active text retained |
| U07-T09 malicious XML | DTD/entities rejected in body and nonbody parts; XML depth/node limits tested |
| U07-T10 relationships | External document relationships rejected without fetching; unsafe complex/simple fields in headers also rejected |
| U07-T11 drawing | Unsupported drawing/textbox warning; representable visible text retained |
| Security/resource lifecycle | Invalid ZIPs, archive/file/text/paragraph limits; actual bounded worker, timeout/cancellation cleanup; source UUID/hash/revision checks and result-metadata reference validation |
| Persistence/integrity | Actual owned DOCX baseline stored once; original/working snapshots and protected digest agree; ownership/repeated/stale/concurrent/rollback regressions pass |
| Document fidelity | All five independent existing DOCX fixtures preserve manifest text in source order; original bytes unchanged; all 80 U00 native fidelity cases pass |

## Regression correction and environment

A full run initially passed 451 backend cases. After adding the alternate unsafe-header-field regression, a rerun exposed an existing timing-dependent U04 failure: **451 passed, one failed** (`test_slow_upload_is_bounded`, 97.18 seconds). A timeout could cancel LocalStorage.save while its os.open thread continued, before the descriptor had reached the cleanup try-block. That thread could create an orphan partial file after cancellation.

The narrow correction shields file creation, waits for its descriptor after cancellation, closes it and deletes the incomplete upload before propagating cancellation. A deterministic thread-gated test proves the descriptor is closed and the blob absent; all **43 upload-boundary tests** passed, followed by the final **453-case backend pass**. No test was weakened/skipped or timeout inflated. Broader upload crash/deletion-retry design is unchanged.

Other test corrections: the synthetic template's minor theme font was Cambria rather than an assumed Calibri; the test now explicitly sets a known theme font and verifies that source value. Empty-active-body/deletion-only documents now derive a default style from source defaults instead of emitting an invalid empty style registry. Supported Word style toggles and partial inherited numbering properties have explicit regression tests. A nondecimal/unsupported numbering rendering claim is not made.

Python **3.12.14**, PostgreSQL **17.12**. Used the existing verified portable workspace PostgreSQL tools, a new **resume_modifier_u07_test** database and reused **u06_owner** role with **rolsuper=false, rolcreatedb=false, rolcreaterole=false**. Server binds only **127.0.0.1:55432**; migration head stays **0002**. No existing role password was changed. Cluster stopped cleanly after final verification. No system service/data directory, WSL repair, external inference or production database was used.

Native worker/temp-file/PostgreSQL tests ran with explicit sandbox escalation and workspace-local basetemp, following the host limitations already observed in U06. Dependency installation needed network access; frozen offline sync subsequently passed. Docker/Compose, POSIX runtime and hosted CI remain unobserved.

## Limitations and stop boundary

No U07 acceptance blocker remains. Native extraction does not establish reconstruction/export fidelity or true pagination. Source paper layouts/column declarations are blueprints. Complex floating layouts, conditional table styles/borders/shading, certain script/font selectors, fields, tab stops/effects, numbering restart policies, unsupported symbols and unsupported table grids require review or fail closed when CDM cannot represent them safely. Word page-count metadata can be stale; actual page enforcement remains with later rendering. No calibrated semantic/layout accuracy score is claimed.

Hidden/deleted text is intentionally excluded from the active baseline but remains in immutable source bytes. Header/footer definitions can be inactive variants; consumers must honor bindings rather than treat all stories as simultaneously visible. Original package bytes remain essential. Source references identify nodes, not a universal safe patch operation or character-offset mapping for split runs; future patch engines must enforce source/revision/protected-content rules independently.

Native-section/numbering sidecars must be retained by future parsing-result persistence. U05's baseline adapter stores the CDM, not those sidecars; no migration or background workflow is implemented here. Unsupported table fallbacks consume attempted-parse budgets conservatively and are not certified for unchanged numbering/rendering. Worker memory caps are not an OS filesystem/network sandbox. Existing U04 crash/orphan and deletion-failure limitations remain outside the specifically corrected file-open cancellation race.

Uploads remain pending until future integration calls the parser and initializer. No public parsing UI/endpoint, automatic approval, AI, OCR, semantic classification, reconstruction, editing or export is enabled. Frontend source is unchanged and its regression suite passed; no new frontend build/browser claim is made. U08 has not started.

Evidence: [backend tests](evidence/backend-tests.xml), [backend coverage](evidence/backend-coverage.json), [frontend tests](evidence/frontend-tests.xml), [frontend coverage](evidence/frontend-coverage.json), [U00 fidelity regression](evidence/u00-regression.xml), [PostgreSQL metadata](evidence/postgres.json). Full producer contract: [contracts.md](contracts.md).

Local branch **codex/u07-docx-parsing**. Work remains uncommitted and reviewable, including preserved earlier U06 changes. No push/deployment is claimed. Stop and await a new explicit unit assignment before U08.
