# U10 test report

Implementation/final native verification: **2026-12-02, Asia/Calcutta**. Authorization: user's “Implement the U10”, against constitution, PRD Unit U10/8.4–8.5, architecture and U00/U05–U09 contracts.

**Status: PASS for mandatory native U10 acceptance within the documented support boundary.** All 706 tests pass without failures/errors/skips. Eleven PDF fixtures meet U00 fidelity gates and visual review; DOCX flow remains a structural review candidate. Linux container runtime/hosted CI remain unverified. U11 has not started.

## Implemented functionality

Added a deterministic read-only CDM adapter producing frozen editable page/block structures, original page sizes/margins/columns, placements and explicit style mappings. Original nested paragraphs/runs/links, tables/rows/cells, lists/items, styles and source anchors remain in typed CDM blocks. No original/working CDM, uploaded source, protected hash or revision is changed. No edit permission, factual confirmation or proposal approval is granted.

Native PDF text uses source positions and column grouping. Simple native DOCX uses flow layout with exact structural retention and explicit pagination/table-appearance/numbering uncertainty. Unsupported complex layouts are blocked with reasons rather than silently replaced by a template. Missing/aliased fonts receive a safe disclosed fallback and require review. Plan validation recomputes the entire source/revision/digest-bound result; missing or forged blocks and stale sources fail.

Added escaped inert HTML and actual offline sandboxed Chromium measurement. JavaScript/resources/navigation links are inert, all network requests are denied, service workers/downloads are disabled and browser contexts are ephemeral. The fixed trusted measurement program detects actual text clipping/overlap. Overflow blocks reconstruction; text is never hidden or shrunk to force a pass. Time/HTML/PDF/node/page/span/word/raster budgets and failure/timeout/cancellation cleanup are tested.

Actual reopened output PDF is compared to immutable source hash/CDM text and source pages using U00's page-count, logical-text, geometry, font and drawing gates. Raster statistics and source/output contact sheets supplement measurements. Automated reports always retain visual-review requirements and never authorize editing. These are internal comparison PDFs, not public export APIs or stored export artifacts.

## Files created

- `backend/app/reconstruction/__init__.py`, `contracts.py`, `service.py`, `html.py`, `renderer.py`, `fidelity.py`.
- `backend/tests/unit/test_reconstruction.py`, `test_reconstruction_edges.py`, `test_reconstruction_renderer.py`.
- `backend/tests/integration/test_reconstruction_fidelity.py`.
- `backend/tests/persistence/test_reconstruction_integrity.py`.
- `docs/RECONSTRUCTION.md`.
- `specs/units/U10-layout-reconstruction/spec.md`, `contracts.md`, `plan.md`, `tasks.md`, `acceptance.md`, this report and the evidence files listed in `evidence/README.md`.

## Files modified for U10

- `backend/tests/conftest.py`: synthetic positioned/flow fixture and mandatory real-browser fixture.
- `backend/pyproject.toml`, `backend/uv.lock`: Playwright **1.65.2**, the architecture-approved real browser renderer; one new installed dependency. Existing greenlet is reused. Frozen offline sync checks **54 installed packages**.
- `.github/workflows/ci.yml`: explicitly provision managed Chromium/Linux dependencies before mandatory backend tests.
- `backend/Dockerfile`: provision Chromium and runtime libraries under `/opt/playwright`, readable by the existing unprivileged runtime user. Sandbox remains enabled.
- `.gitignore`: ignore U10 scratch artifacts.
- `README.md`, `docs/DEVELOPMENT.md`: current stage and browser/test setup.

Prior uncommitted U06/U07/U08/U09 work is preserved. Git diff against HEAD includes those units; the lists above identify U10-specific work. No parser/section source, CDM schema, repository/model/migration, public HTTP route, frontend source, historical report or U00 source/fixture was changed for U10.

## Actual final tests

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend unit/adversarial | 421 | 0 | 0 |
| Backend HTTP/adapter/native rendering integration | 58 | 0 | 0 |
| Backend real PostgreSQL | 119 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| **Backend total** | **603** | **0** | **0** |
| Frontend regression | 23 | 0 | 0 |
| U00 native document fidelity | 80 | 0 | 0 |
| **Unique test total** | **706** | **0** | **0** |

U10 adds **51 cases** beyond U09: 34 unit/adversarial, 16 real native integrations and one stored-baseline PostgreSQL integrity case. Counts are parsed from final retained JUnit XML without double-counting. Final backend **603 passed in 267.50s**, frontend **23 passed** (Vitest **12.98s**), U00 **80 passed in 75.88s**. Existing Starlette HTTPX TestClient deprecation warning remains. Only synthetic fixtures/test credentials are used; no production documents, inference keys or external AI calls.

Actual integrations include 11 independent U00 source PDF fixtures, real clipping and overlap failures, a real simple DOCX table-to-HTML-to-PDF text/structure check and two blocked graphic PDFs. The new PostgreSQL test initializes an owned synthetic original via existing U05 initialization, reconstructs it and verifies unchanged original/working CDM, protected hash and revision. Existing authorization, stale revisions, concurrency, upload security, cleanup and rollback tests all pass.

From backend/, with TEST_DATABASE_URL set to the dedicated disposable database and TEST_OCR_TESSDATA_PATH to the pinned model directory:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U10-layout-reconstruction/artifacts/backend-final --cov=app --cov-report=term-missing --cov-report=json:../specs/units/U10-layout-reconstruction/artifacts/backend-coverage.json --junitxml=../specs/units/U10-layout-reconstruction/artifacts/backend-tests.xml --tb=short
```

Frontend: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U10-layout-reconstruction/artifacts/frontend-tests.xml`. U00 from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U10-layout-reconstruction/artifacts/u00 --junitxml=specs/units/U10-layout-reconstruction/artifacts/u00-regression.xml --tb=short`.

## Measured coverage and other checks

- Backend statements **3442/3552 = 96.9032%**, branches **1070/1160 = 92.2414%**, combined **95.7555%**, exceeding 80%.
- Reconstruction statements **335/350 = 95.7143%**, branches **118/128 = 92.1875%**, combined **94.7699%**, exceeding 90%. Contracts and renderer are **100%** measured Python statements/branches; HTML **97.7778%**, adapter **93.9850%**, fidelity comparison **90.9091%** combined. Coverage does not measure Chromium internals or universal layout accuracy.
- Existing protected baseline/initializer remain **100%** measured statements/branches.
- Frontend **51/51 statements**, **44/44 lines**, **12/12 functions**, **34/36 branches = 94.4444%**.
- Ruff lint/format pass for **102 backend Python files**; strict mypy passes **57 app files**.
- Frozen offline dependency sync passes for **54 packages**.
- Frontend ESLint, typecheck, production Webpack build and synthetic secret-canary scan all pass. **37 public build artifacts** contain no server-secret canaries.
- `docker compose --env-file .env.example config --quiet` passes. Image/runtime not claimed.
- `git diff --check` passes; only existing Windows line-ending conversion notices remain.

## U00 fidelity and visual evidence

| Family | Fixtures | Pages | Largest origin shift | Largest font-size delta |
| --- | ---: | ---: | ---: | ---: |
| Single-column | 4 | 4 | 1.534922pt | 0.005000pt |
| Two-column | 3 | 3 | 1.534922pt | 0.005000pt |
| Sidebar | 2 | 2 | 1.534922pt | 0.005000pt |
| Multi-page | 2 | 4 | 1.534922pt | 0.005000pt |
| **Total** | **11** | **13** | | |

Fixtures: single_01–04, two_column_01–03, sidebar_01–02 and multi_pdf_01–02. All retain exact normalized logical text and page count, page dimensions within 1pt, origins within 3pt single-column/4pt multicolumn or multipage, font sizes within 0.5pt, source/output drawing counts and zero clipped/overlapping words. Independent fixture manifest text is also checked. Helvetica-to-Arial aliasing is disclosed in every applicable plan; actual measured drift stays within the existing boundary.

Every one of the 13 original/output page pairs was visually inspected in the final five contact sheets. No missing text, broken glyphs, clipping, text overlap, changed columns or unintended page growth was observed. The source order/visual hierarchy remains recognizable. Raster data uses 144 DPI with top-left registration and white padding; no universal pixel cutoff is invented. Per-fixture metrics are in `evidence/fixture-fidelity.json`; reviewed contacts and hashes are recorded in `evidence/visual-review.json`.

Simple DOCX flow preserves its complete table/cell text in an actual Chromium render but **is not declared Word-equivalent**. Native borders/padding/numbering/story/pagination details absent from CDM remain review-only/blocked. Existing U00 native Word/table fidelity regressions pass unchanged; they do not establish the new HTML flow's visual equivalence. No U10 native DOCX export or editor pagination support is claimed.

## Acceptance verification

| Gate | Actual result |
| --- | --- |
| T01 single column | Original block arrangement retained; four actual source/output fixtures pass |
| T02 two columns | Original column membership/coordinates and logical order retained; three two-column/two sidebar fixtures pass |
| T03 table | Exact row/cell/width/source structure retained; real simple DOCX cells render completely; appearance review explicit |
| T04 missing font | Fixed safe fallback and FONT_FALLBACK; malicious font string never becomes executable CSS |
| T05 custom margins | Exact page/margin metadata and corresponding flow CSS retained |
| T06 bullet indentation | Original indent/first-line values and list/item/start structure retained; exact native marker uncertainty explicit |
| T07 overflow | Real Chromium clipping and overlap cases rejected; no hidden overflow or font shrinking |
| T08 missing block | Missing/forged blocks/order/style/source and stale revision rejected by recomputation |
| T09 unsupported | Graphics/rotation/images/geometry gaps/merged tables/stories/breaks/category-only content blocked explicitly |
| T10 unchanged document | Exact typed blocks/logical text and immutable persisted snapshots; actual reopened source/output content passes |
| Security/limits | Escaped HTML/CSS, inert links, network denial, browser sandbox, size/work budgets, cleanup on error/timeout/cancel |
| Regressions | Full PostgreSQL/security/parser/frontend/U00 suites pass without failures/skips |

## Environment and corrections

Python **3.12.14**, Node **24.3.0**, Playwright **1.65.2**, real installed Chrome **158.0.8127.38** on Windows. Browser sandbox was enabled. Dependency installation initially found no offline Playwright wheel; the declared pinned package was installed from the configured package registry, then frozen offline sync passed. No additional production dependency was introduced.

PostgreSQL **17.12**, disposable database **resume_modifier_u10_test**, existing **u06_owner** (`rolsuper=false`, `rolcreatedb=false`, `rolcreaterole=false`), loopback **127.0.0.1:55432**, migration head **0002**. Initial cluster startup used its default 5432; only that workspace-owned cluster was restarted with the documented explicit test port before testing. No role password changed or system service/database was used. Cluster stopped cleanly after verification.

Existing OCR integration uses U08's pinned English data and tesserocr **2.13.0**/Tesseract **5.5.4**; no OCR code/model changes were made. Initial fixtures violated CDM's required unassessed/unknown-font warnings; fixtures were corrected to valid synthetic source contracts. Chromium measurement exposed that the PDF API requires inches rather than CSS pt strings; page size conversion was corrected before the final run. An initial native test run lacked its scratch parent; the final workspace basetemp was explicitly created. An initial restricted unit/coverage run stalled and was interrupted; final native-permission unit and complete suite runs pass. All final backend tests ran after the last application/test code change.

## Limitations and unit boundary

Support remains fixture-bounded, not unrestricted PDF reconstruction. Broader fonts, scripts, dense layouts, unusual columns, images/drawings, PDF tables and complex native DOCX details require review or an alternative source. Flow DOCX is structural/review-only; no verified Word pagination or exact border/marker reconstruction is claimed. OCR candidates remain unverified. Confidence is a heuristic ceiling, not a measured probability or approval. Automated fidelity retains a visual-review requirement.

The renderer is an internal primitive; future job integration must add deployment-specific concurrency/OS resource admission. Browser RSS is not assigned a new OS job quota here. No public renderer endpoint, reconstruction confirmation, editor mutations, protected-content editing, AI generation, native DOCX export, public download, migration or workflow UI was implemented. U11 and later units remain unstarted.

Retained environment limitation: U08's Docker libnetwork/containerd datastore reported I/O/read-only failures. U10 validates Compose configuration and supplies browser provisioning, but does not repair/restart Docker or claim a successful Linux image/runtime/hosted CI run. Linux Chromium/font/sandbox operation still needs verification on a healthy host; native mandatory U10 gates pass.

Changes remain uncommitted on **codex/u10-layout-reconstruction** with earlier unit work preserved. No commit, push, merge or deployment was requested.
