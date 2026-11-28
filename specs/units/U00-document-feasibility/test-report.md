# U00 completion report

Unit: Document reconstruction feasibility spike. Approved and implemented: 2026-11-29.

Technical status: **PASS for the bounded feasibility experiment. Unrestricted PDF support: NO-GO.**

Commit reference: U00 delivery commit titled `feat(U00): implement and verify document feasibility spike`; resolve its hash from repository history after delivery.

## Implementation summary

Implemented a standalone, offline experiment: 20 synthetic fixtures and independent expectations; immutable source/CDM and separate working CDM; PDF/DOCX extraction and conservative classification; approved sample skill and summary edits; protected-content validation; escaped positioned HTML; real Chromium PDF export; editable native DOCX export; real Word rendering; reopened-content, geometry, drawing and raster checks; bounded corpus workers and visual-review evidence.

Fourteen fixtures meet both-format text/layout gates and visual review. Six are explicitly excluded: two scans, two graphic-heavy PDFs, a merged-cell DOCX and a bordered-table DOCX whose PDF reconstruction loses borders. The exclusion is a measured feasibility boundary, not a failing mandatory test hidden from this report.

## Files created and modified

Created under `experiments/document_feasibility/`:

- Required scripts: `extract_pdf.py`, `extract_docx.py`, `reconstruct.py`, `export_pdf.py`, `export_docx.py`.
- Supporting modules: `models.py`, `guards.py`, `validation.py`, `generate_fixtures.py`, `measure.py`, `render_docx.py`, `render_word.ps1`, `run.py`, `refresh_measurements.py`, `render_for_review.py`, package initializer.
- Tests: `tests/conftest.py`, `test_unit.py`, `test_security.py`, `test_exports.py`, `test_fidelity.py`, `test_runner.py`, test initializer.
- Data/configuration: 20 PDF/DOCX fixtures, `fixtures/manifest.json`, `pyproject.toml`, `requirements.lock.txt`.
- Reports: `README.md`, `feasibility_report.md`, `evidence/README.md`, `evidence/tests.xml`, `coverage.json`, `coverage.xml`, `results.json`, `review-index.json`.

Also created `experiments/__init__.py` and root `.gitignore`. Modified root `README.md` and all six U00 specification documents to record approval and measured results. The supplied PRD, architecture, constitution and agent rules are preserved. Generated exports, PNGs, temporary test files and the isolated environment are ignored by Git.

## Actual test results

Final execution: **80 passed in 54.18 seconds; zero failures, errors or skips.** All U00-T01–T10 scenarios pass. No mandatory renderer test was mocked or skipped.

| Exclusive test-file grouping | Total | Passed | Failed | Skipped |
| --- | ---: | ---: | ---: | ---: |
| Core unit cases | 25 | 25 | 0 | 0 |
| Security cases | 39 | 39 | 0 | 0 |
| Export/integrity cases | 11 | 11 | 0 | 0 |
| Fidelity cases | 3 | 3 | 0 | 0 |
| Corpus-runner cases | 2 | 2 | 0 | 0 |
| **Total** | **80** | **80** | **0** | **0** |

The suite includes six real-renderer integration tests. Fidelity and integration markers overlap. This was the full U00 regression run; corpus trials and visual inspection are additional evidence, not counted as pytest tests.

Statement coverage: **756/890 = 84.9438202247191%**, excluding test files and including CLI/helpers. `guards.py` and `validation.py` each measured **100%**. Branch coverage was not measured. Application backend/frontend coverage is not applicable yet.

Ruff lint passed, Ruff formatting passed for 22 Python files, and mypy passed for 15 source files. Exact reproduction commands, runtime setup and the frozen environment are documented in the [experiment README](../../../experiments/document_feasibility/README.md). Final pytest arguments used `--strict-markers` through configuration, workspace `--basetemp`, `--cov-config=experiments/document_feasibility/pyproject.toml`, JSON/XML coverage reports and JUnit XML. The [evidence snapshot](../../../experiments/document_feasibility/evidence/README.md) contains actual executed results.

After making Word cleanup restore its original link-update preference and always release the owned automation instance, the real Word table roundtrip was rerun separately: **1 passed in 17.09 seconds**. This targeted rerun is additional to the 80-test regression result. Final documentation validation confirmed 27 local links resolve and the saved PRD still matches the attachment byte-for-byte.

## Acceptance verification

| Requirement / gate | Evidence |
| --- | --- |
| FR-004 Parsing and sections | Exact independent logical text/order on every reconstruction candidate |
| FR-005 Reconstruction | Minimal CDM and HTML; measured geometry gates on 14 fixtures |
| FR-006 Design | Original 3/4 pt displacement, 0.5 pt font and 1 pt page-size limits retained |
| FR-023 PDF | Real Chromium; approved/protected text and overflow validation |
| FR-024 DOCX | Native editable OOXML; structural and real Word-rendered validation |
| FR-030 Boundary reporting | Measured component evidence and explicit unsupported reasons, no invented confidence percentage |
| Corpus | 20 synthetic inputs across every requested family |
| Protected content | Immutable snapshots; approval/confirmation guards; exact before/after and export checks |
| Unsupported handling | Explicit exclusions and lost-border rejection; no silent generic template |
| Visual evidence | 95 pages from 75 PDFs individually inspected, image hashes recorded |
| Security | Invalid/encrypted inputs, archive/XML limits and entity encodings, HTML/CSS injection, unauthorized edits, stale revisions, export tampering and overwrite protection tested |
| Quality | All mandatory tests and measured coverage gates pass; lint/format/type checks pass |

The complete matrix, visual comparison results and recommended V1 boundary are in the [feasibility report](../../../experiments/document_feasibility/feasibility_report.md). Support is established for those specific fixtures, not arbitrary input files.

## Failures investigated before the passing run

Bundled-runtime venv bootstrap lacked pip; the runtime's `pip --python` populated the environment. Sandbox temporary-directory/Chromium restrictions required workspace temporary files and an authorized unsandboxed renderer run. Chromium PDF units were corrected from `pt` to inches. Word COM cleanup was corrected to pass reference arguments. The packaged DOCX renderer could not find LibreOffice; the approved specification's Word alternative supplied the visual evidence.

A table regression exposed page-column inference being applied incorrectly during output verification. It now checks the emitted PDF content-stream order. Exact full-line DOCX geometry matching replaced substring matching that confused a job title with a summary prefix. The authored right-sidebar fixture had overlapping source text; the generator and source were corrected and rerun. The affected table fixtures were rerun, and saved other outputs were independently reinspected. The final complete suite passes after these fixes; historical errors remain in corpus evidence for audit.

## Limitations, security findings and technical debt

This is a synthetic-data feasibility spike, not a production upload sandbox. Bordered-table PDF reconstruction, merged/nested tables, OCR, graphics, unsupported fonts, general list/run semantics, arbitrary columns, freeform editor pagination and Linux DOCX rendering remain unresolved. Helvetica-to-Arial substitution is disclosed and measured. PDF margins use a 36 pt experiment default. Source DOCX geometry depends on real Word rendering; approved longer text may wrap differently between formats without page growth.

Raster statistics supplement content, geometry, drawing-preservation and visual gates. A universal pixel threshold for unknown real resumes is not established. The native DOCX route preserves bordered tables; the HTML/PDF route does not, so combined support remains excluded.

File/ZIP/XML checks and the 60-second worker timeout do not establish production OS isolation, process-tree crash cleanup, ownership or durable approval state. These remain later-unit work. No unresolved test-detected protected-content violation remains. No real personal data, external document hyperlink fetches, API keys, hosted AI calls or paid inference were used.

## Dependency readiness and next-unit gate

U00 demonstrates a narrow feasible route with explicit exclusions. Prefer native DOCX patching; start production PDF support conservatively and validate each document. Do not promise unrestricted reconstruction.

**U01 has not started. Stop for user review and approval before implementing it**, as required by the supplied development rules. No provider availability, application readiness or deployment claim is made.
