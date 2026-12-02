# U09 test report

Implementation/final verification: **2026-11-30, Asia/Calcutta**. Authorization: user's “Start with U09”, against constitution, PRD Unit U09/8.3, architecture and existing U05–U08 contracts.

**Status: PASS for mandatory native U09 acceptance.** All 655 backend/frontend/document fidelity cases pass without failures or skips. U10 has not started. No deployment, hosted CI or Linux container runtime success is claimed.

## Implemented functionality

Added deterministic English heading aliases, typography and PDF positional review, semantic boundaries, missing/ambiguous presence and distinct stable duplicate-section IDs. Results are frozen, source-bound sidecar annotations. Original bytes/CDM and working snapshots, source text/runs, source types/protection, layout/styles/structure, hashes and revisions remain unchanged. Every annotation remains content-protected and the result explicitly grants no edit permission.

Protected source sections and detected semantic experience context cannot become editable summary/skills. Context crosses pages/native sections and strengthens through table containers; multi-column cells isolate editable-like heading scope. Lists, links, DOCX headers/footers and long/multiline prose are excluded from heading promotion. Date-range evidence downgrades editable-like spans to protected review. Unknown/ambiguous/low-confidence/layout-warning cases expose explicit reasons rather than silently authorizing modifications.

Explicit technical-skill subcategories retain exact original labels, values, paragraph IDs and Unicode codepoint offsets. Existing CDM categories remain separately available. No skills, metrics, factual claims, experience rewrites or confirmations are generated. CI/CD, C++ and .NET are preserved. Work is bounded by existing CDM limits plus 2,000 leaves, 500 annotations and 2,000 extracted category values.

Analysis binds document UUID, source SHA-256, revision and full canonical digest. Recomputing validation rejects stale or forged annotations. Optional classification is a typed protocol/request/suggestion interface only; no provider call, model, executable tools, credentials, network or suggestion application exists. Requests exclude body content and arbitrary unknown headings. Connection remains dependent on U12/U13.

## Files created

- `backend/app/sections/__init__.py`, `aliases.py`, `contracts.py`, `optional.py`, `service.py`.
- `backend/tests/unit/test_sections.py`, `test_section_edges.py`.
- `backend/tests/integration/test_section_producers.py`.
- `backend/tests/persistence/test_section_integrity.py`.
- `docs/SECTIONS.md`.
- `specs/units/U09-section-identification/spec.md`, `contracts.md`, `plan.md`, `tasks.md`, `acceptance.md`, this report and the evidence snapshots described in `evidence/README.md`.

## Files modified for U09

- `backend/tests/conftest.py`: synthetic section-document fixture with explicit Unicode decoding and representative body/heading styles.
- `.gitignore`: U09 scratch artifacts ignored.
- `README.md`, `docs/DEVELOPMENT.md`, `docs/CDM.md`: current stage and sidecar usage/protection boundaries.

Existing uncommitted U06/U07/U08 work is preserved. Git diff against HEAD includes those units; the lists above identify U09-specific changes. No dependency/lockfile, CDM schema, database model/repository/migration, parser source, frontend source, CI/container setting or historical report was changed for U09.

## Actual final tests

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend unit/adversarial | 387 | 0 | 0 |
| Backend HTTP/adapter/native producer integration | 42 | 0 | 0 |
| Backend real PostgreSQL | 118 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| **Backend total** | **552** | **0** | **0** |
| Frontend regression | 23 | 0 | 0 |
| U00 native document fidelity | 80 | 0 | 0 |
| **Unique total** | **655** | **0** | **0** |

U09 adds 47 cases over U08: 43 unit/adversarial, three actual PDF/DOCX/OCR producer integrations and one PostgreSQL stored-baseline integrity case. Final backend: **552 passed in 141.86s**. Frontend: **23 passed**, Vitest duration **6.06s**. U00: **80 passed in 67.30s**. Counts are parsed from retained JUnit XML, with no double-counting of security/fidelity cases. Existing Starlette HTTPX TestClient deprecation warning remains. Only synthetic fixtures/local test credentials are used; no production documents, inference keys or external AI calls.

The real parser tests verify PDF source pages/categories/protected digest, native DOCX table categories/header exclusion and OCR unverified-source review with unchanged candidate content. The new PostgreSQL test initializes an owned synthetic DOCX baseline via existing U05 initialization, then verifies that analysis leaves original/working CDM, protected hash and revision identical. Existing authorization, stale revision, concurrency, malicious upload, cleanup and rollback regressions all pass.

From `backend/`, with `TEST_DATABASE_URL` set to the dedicated disposable database and `TEST_OCR_TESSDATA_PATH` to the absolute provisioned model directory:

```powershell
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U09-section-identification/artifacts/backend-final --cov=app --cov-report=term-missing --cov-report=json:../specs/units/U09-section-identification/artifacts/backend-coverage.json --junitxml=../specs/units/U09-section-identification/artifacts/backend-tests.xml --tb=short
```

Frontend: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U09-section-identification/artifacts/frontend-tests.xml`. U00 from root: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U09-section-identification/artifacts/u00 --junitxml=specs/units/U09-section-identification/artifacts/u00-regression.xml --tb=short`.

## Actual coverage and checks

- Backend statements **3107/3202 = 97.0331%**, branches **952/1032 = 92.2481%**, combined **95.8668%**; exceeds 80%.
- Section core statements **301/312 = 96.4744%**, branches **110/120 = 91.6667%**, combined **95.1389%**; exceeds 90%. Individual section service combined coverage is **93.5185%**; aliases/contracts/optional interface are **100%** measured Python statements/branches. Protocol coverage does not imply inference integration.
- Existing protected baseline and initialization services remain **100%** measured statements/branches.
- Frontend: **51/51 statements**, **44/44 lines**, **12/12 functions**, **34/36 branches = 94.4444%**.
- Ruff lint and format checks pass for **91 backend Python files**; strict mypy passes **51 app source files**.
- Frozen offline `uv sync` checks **53 packages**, with no U09 dependency changes.
- Frontend ESLint, typecheck and production Webpack build pass. The synthetic server-secret canary scan passes over **37 public build artifacts**.
- `git diff --check` passes (only existing Windows line-ending conversion notices).

## Acceptance verification

| Gate | Actual verification |
| --- | --- |
| T01–T04 aliases | Parameterized Skills, Career Objective, Employment History and Technical Competencies assertions pass |
| T05 categories | Exact inline/standalone labels and values, original offsets, compound names and existing CDM category retention pass |
| T06 table heading | Classification/category extraction retains unchanged tables; cross-cell protection tested |
| T07 missing summary | Explicit absent professional_summary presence passes |
| T08 unknown heading | unknown/review result; arbitrary label omitted from requests |
| T09 duplicates | Distinct stable source-derived IDs and exact member boundaries pass |
| T10 ambiguity | Unknown protected result, reason codes and minimal source-bound optional request; no inference |
| Experience safety | Declared experience, cross-page context, table contexts, list subheadings and month/year date-range evidence remain protected |
| Integrity | Canonical bytes/protected digest unchanged, frozen literal protection, stale revision/same-revision source change and forged analysis rejected |
| Untrusted/resource handling | Malicious prose stays data; links/stories/position/low-confidence reviewed; invalid references and annotation/value expansion bounds rejected |
| Regressions | Full real PostgreSQL/security/parser/frontend/U00 suites pass without skips |

## Environment, corrections and limitations

Python **3.12.14**, Node **24.3.0**, PostgreSQL **17.12**. Dedicated database **resume_modifier_u09_test**, existing nonprivileged **u06_owner** role (`rolsuper=false`, `rolcreatedb=false`, `rolcreaterole=false`), loopback **127.0.0.1:55432**, migration head **0002**. No test-role password was changed. Workspace-owned cluster stopped cleanly after verification. Native process and local database tests ran with the necessary Windows permissions and workspace scratch directories.

OCR integration uses existing U08 tesserocr **2.13.0**, Tesseract **5.5.4**, pinned English model SHA-256 **7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2**. No new model provisioning or dependency was needed.

Initial synthetic fixture reads exposed Windows default decoding; explicit UTF-8 corrected it. Actual DOCX output exposed an overconservative category suppression under a layout warning; exact snippets are now retained when UNVERIFIED_SOURCE is the only reason, with review/protection unchanged. Final full tests ran after the final code change. Frontend type generation initially rejected an unset public API URL; the documented example value corrected the environment. The secret scanner initially rejected missing synthetic canaries; the final build/scan uses the documented public test canaries, never real credentials.

English heuristics cannot guarantee universal semantic accuracy or factual truth. Legitimate Skills/Summary sections following protected experience may require review. Unusual/language-specific headings and ambiguous layouts remain unknown/review. Category values are source snippets, not verified skills. OCR candidates retain their unverified status. Human review/correction, public workflow orchestration, persistence of annotations, reconstruction, export and editing are outside U09.

Retained U08 infrastructure limitation: Docker's libnetwork/containerd datastore failed with I/O/read-only errors. U09 makes no container changes and did not repair/restart Docker or repeat those builds. Linux image/runtime and hosted CI remain unverified; mandatory native U09 tests pass. No other known blocker prevents U09's assigned acceptance.

Changes remain uncommitted on **codex/u09-section-identification**; no push, merge or deployment was requested. U10 remains unstarted.
