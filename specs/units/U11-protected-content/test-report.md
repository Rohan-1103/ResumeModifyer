# U11 test report

Implementation/final native verification: **2026-12-02, Asia/Calcutta**. Authorization: user's “Start U11”, against constitution, PRD Unit U11/9/31.4, architecture and U05/U09/U10 contracts.

**Status: PASS for mandatory native U11 acceptance.** All **791 tests** pass without failures/errors/skips. Protected validator/contracts/ownership adapter have **100% measured statements and branches**. U12 has not started. No hosted CI, deployment or Linux container runtime success is claimed.

## Implemented functionality

Exposed U05's exact canonical protected representation without changing policy 1.0 checksums. It retains exact Unicode/whitespace, text, headings, hyperlinks, node/section order, table/list structure and protected asset identity. Both original CDM fixtures produce hashes identical to the committed U05 implementation. No uploaded source, original/working document or stored checksum is rewritten.

Added read-only guards for typed operation footprints and completed candidate documents. Locks come from the trusted original, explicit server locks, conservative U09 analysis and server A/B mode. U09 can strengthen locks but cannot unlock originally protected content. Mode A additionally preserves current summary content, including a previously accepted Mode B summary. Unknown/protected source sections remain protected.

Nested target/destination/affected nodes, stale source/revision bindings, frontend editable flags, forged policy metadata and protected text/structure mutations fail closed. Completed validation runs independently of the claimed intent. It also checks immutable metadata/provenance and bounded allowed style changes. Shared styles and effective styles across unchanged logical text ranges are validated, preventing hidden-run reassignment with an unchanged checksum. Formatting permission flags remain authoritative. No operation is applied and every result explicitly grants no edit permission.

Added owned read-only adapters resolving active workflow/resume ownership and stored mode, checking baseline/source/hash and revision consistency, then running the same guard. Existing database immutable-source/snapshot/revision triggers remain unchanged. Future patch writers must enforce approval/evidence/skill/fact checks and revalidate under atomic revision compare-and-swap; receipts are not mutation capabilities.

## Files created

- `backend/app/protection/__init__.py`, `contracts.py`, `service.py`, `persistence.py`.
- `backend/tests/unit/test_protection.py`, `test_protection_edges.py`.
- `backend/tests/persistence/test_owned_protection.py`.
- `backend/tests/integration/test_protection_pipeline.py`.
- `backend/tests/protection_helpers.py`.
- `docs/PROTECTION.md`.
- `specs/units/U11-protected-content/spec.md`, `contracts.md`, `plan.md`, `tasks.md`, `acceptance.md`, this report and the snapshots described in `evidence/README.md`.

## Files modified for U11

- `backend/app/cdm/baseline.py`: extract `canonical_protected_content`; existing `protected_digest` hashes the identical representation.
- `backend/tests/conftest.py`: authored synthetic summary/skills/experience/education fixture.
- `.github/workflows/ci.yml`: explicit U11 component coverage run with `--cov-fail-under=100` after the full backend suite; YAML parses. No hosted execution claimed.
- `.gitignore`: ignore U11 scratch artifacts.
- `README.md`, `docs/DEVELOPMENT.md`, `docs/CDM.md`: stage, protected checksum/guard usage and mandatory coverage gate.

Existing uncommitted U06–U10 work is preserved. Git diff against HEAD includes those units; this list identifies U11-specific changes. No dependency/lockfile, parser/section/reconstruction source, CDM schema, repository/database model/migration/trigger, public HTTP route, frontend source, historical report or U00 source/fixture was changed for U11.

## Actual final tests

| Category | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: |
| Backend unit/adversarial | 489 | 0 | 0 |
| Backend HTTP/adapter/native rendering integration | 59 | 0 | 0 |
| Backend real PostgreSQL | 135 | 0 | 0 |
| Backend existing security | 5 | 0 | 0 |
| **Backend total** | **688** | **0** | **0** |
| Frontend regression | 23 | 0 | 0 |
| U00 native document fidelity | 80 | 0 | 0 |
| **Unique total** | **791** | **0** | **0** |

U11 adds **85 cases** beyond U10: 68 unit/adversarial, 16 real PostgreSQL cases and one actual parser/protection/Chromium integration. Final full backend **688 passed in 289.17s**; frontend **23 passed** (Vitest **9.15s**); final U00 **80 passed in 62.08s**. The separate 100% component gate passed **85 tests in 38.18s**. Repeated component tests are not double-counted. Counts are parsed from retained final JUnit XML. Existing Starlette HTTPX TestClient deprecation warning remains. Only synthetic fixtures/local test credentials are used; no production resumes, provider keys or external AI calls.

The full suite includes existing U10 Chromium comparisons for all 11 source PDF fixtures, actual OCR workers, ownership/security, immutable baseline, concurrency and rollback regressions. The new integration parses a real synthetic source PDF, validates permitted spacing against its original, renders through sandboxed Chromium and verifies U00 fidelity/protected checksum preservation. The new PostgreSQL cases verify stored mode/ownership, inactive/pending/corrupt state handling, unchanged snapshots after validation and a late validation rejected after an actual committed revision advance.

From backend/, with a dedicated TEST_DATABASE_URL, absolute pinned TEST_OCR_TESSDATA_PATH and working browser setup:

```powershell
# This host session required an explicitly writable native temporary directory.
$env:TEMP=(Resolve-Path ../specs/units/U11-protected-content/artifacts/browser-temp).Path
$env:TMP=$env:TEMP
.venv/Scripts/python.exe -m pytest tests -q --basetemp=../specs/units/U11-protected-content/artifacts/backend-verified --cov=app --cov-report=term-missing --cov-report=json:../specs/units/U11-protected-content/artifacts/backend-coverage.json --junitxml=../specs/units/U11-protected-content/artifacts/backend-tests.xml --tb=short
```

Component gate: `.venv/Scripts/python.exe -m pytest tests/unit/test_protection.py tests/unit/test_protection_edges.py tests/persistence/test_owned_protection.py tests/integration/test_protection_pipeline.py -q --basetemp=../specs/units/U11-protected-content/artifacts/coverage-gate --cov=app.protection --cov-report=term-missing --cov-report=json:../specs/units/U11-protected-content/artifacts/protection-coverage.json --cov-fail-under=100 --tb=short`.

Frontend: `npm run test:coverage -- --reporter=default --reporter=junit --outputFile=../specs/units/U11-protected-content/artifacts/frontend-tests.xml`. U00 from root, using the same writable TEMP/TMP: `.venv-u00/Scripts/python.exe -m pytest experiments/document_feasibility/tests -q --basetemp=specs/units/U11-protected-content/artifacts/u00-final --junitxml=specs/units/U11-protected-content/artifacts/u00-regression.xml --tb=short`.

## Actual coverage and checks

- Protection: **296/296 statements**, **136/136 branches**, **100% combined**, both in the targeted gate and final full run. Contracts, guard service and owned adapter each have no missing measured statements/branches. No U11 code is excluded to reach the target.
- Existing baseline/canonical serializer: **72/72 statements**, **24/24 branches**, **100%**. Initializer also remains **100%** measured statements/branches.
- Backend: **3744/3849 statements = 97.2720%**, **1210/1296 branches = 93.3642%**, combined **96.2877%**, above 80%.
- Frontend: **51/51 statements**, **44/44 lines**, **12/12 functions**, **34/36 branches = 94.4444%**.
- Ruff lint/format pass for **111 backend Python files**; strict mypy passes **61 app files**.
- Frozen offline sync checks **54 packages**, with no U11 dependency changes.
- Frontend ESLint, typecheck, production Webpack build and synthetic secret-canary scan pass; **37 public artifacts** contain no server-secret canaries.
- CI YAML parses and includes the 100% validator gate. Hosted CI was not run.
- Exact checksum compatibility with committed U05 verified independently for PDF and DOCX fixtures; values are in `evidence/checksum-compatibility.json`.
- `git diff --check` passes, with only existing Windows line-ending conversion notices.

## Acceptance verification

| Gate | Actual result |
| --- | --- |
| T01 unchanged experience | Canonical representation, exact hash and completed validation pass without modifying original |
| T02 job title | Proposed/actual changes blocked |
| T03 company name | Proposed/actual changes blocked |
| T04 employment date | Proposed/actual changes blocked |
| T05 remove bullet | List/item deletion blocked |
| T06 fabricated achievement | New protected achievement/metric statement blocked |
| T07 font size | Allowed bounded style delta passes; extreme sizes, hiding/color/family changes and invalid line height fail |
| T08 spacing | Bounded before/after paragraph spacing passes with unchanged protected hash |
| T09 education | Proposed/actual education changes blocked |
| T10 ordering | Protected statement/list and section reordering blocked |
| T11 frontend flag manipulation | Unknown editable fields rejected; changed section types/flags/locks cannot authorize an edit; actual owned mode controls checks |
| T12 Unicode/whitespace | NFC/NFD, NBSP, repeated spaces, trailing newline and confusable differences are retained and blocked as mutations |
| Nested/format safety | All protected node kinds/destinations checked, shared locked styles and hidden-run reassignment rejected; safe run split/merge preserved |
| Integrity | Stale/forged intents, source/metadata/provenance changes and corrupt current protected content fail closed |
| Ownership/concurrency | Actual wrong-owner/inactive/mode/baseline/revision cases pass; stale result rejected after committed revision change; validation writes nothing |
| Compatibility/regressions | U05 checksum identity and full U00/U10/backend/frontend regression gates pass |

## Environment and corrections

Python **3.12.14**, Node **24.3.0**, existing Playwright **1.65.2**, installed Chrome **158.0.8127.38**, existing native OCR tooling/data. Browser sandbox remained enabled. This session initially had no usable inherited native temp storage: Chrome and Edge PDF streams failed with `IO.read: Read failed`. An explicit ignored workspace TEMP/TMP directory resolved the synthetic probe and final native tests without changing renderer code or disabling sandboxing.

PostgreSQL **17.12**, dedicated **resume_modifier_u11_test**, existing **u06_owner** (`rolsuper=false`, `rolcreatedb=false`, `rolcreaterole=false`), loopback **127.0.0.1:55432**, migration head **0002**. No role password changed or system service/database was used. Workspace-owned cluster stopped cleanly after final verification.

Initial code/test iterations exposed a helper-placement syntax error, duplicate pytest module names and a fixture that attempted invalid model_copy (which already validates). These were corrected before final checks. Initial corrupt-state tests attempted UPDATEs already forbidden by existing immutable-source/snapshot triggers. They now insert explicitly adversarial initial fixtures to test defensive reads, while legitimate paths still use U05 initialization; triggers were never disabled or weakened. The first full backend pass was interrupted before final verification to finish the PRD's 100% validator target; the complete final suite was then rerun after the last application/test change.

One initial U00 Word-rendering case raised a COM error. Its isolated synthetic fixture subsequently completed all four exports without errors; the complete final U00 suite then passed all 80 cases. No Word process killing, user document changes, system repair or skipped tests were used to obtain the final pass. Earlier failures are not represented as final successful runs.

## Limitations and unit boundary

This is content integrity validation, not patch application, approval, factual validation, skill confirmation, reconstruction confirmation, editor integration or export authorization. Proposed footprints omit executable content; U22 must derive complete footprints from actual validated payloads and independently validate the exact completed candidate before an atomic CAS write. A diagnostic receipt never authorizes a later write. The owned adapter relies on authenticated server owner context and is not a new public endpoint.

The initial formatting allowlist is intentionally narrow: changed font size 8–36pt, paragraph spacing 0–36pt and explicit line height 8–72pt/not below resulting font size. Other style/layout/metadata changes, new styles/sections and arbitrary provenance changes are denied. U09 uncertainty conservatively locks the entire containing source section. Originally unknown/protected parser sections remain locked; no automatic reclassification/unlock mechanism is introduced. Later assigned workflow/evidence features must extend reviewed contracts rather than bypassing these checks.

Legal typography changes can still overflow or change design, so U10 rendering/fidelity and user approval remain separate gates. Existing DOCX flow review and unsupported-layout limits remain. Retained infrastructure limitation: Docker's U08 libnetwork/containerd datastore failure leaves Linux image/runtime and hosted CI unverified. U11 makes no container/runtime/dependency changes or Docker repairs. No known blocker remains for U11's mandatory native acceptance.

Changes remain uncommitted on **codex/u11-protected-content**, preserving earlier unit work. No commit, push, merge, deployment or subsequent unit was requested. U12 remains unstarted.
