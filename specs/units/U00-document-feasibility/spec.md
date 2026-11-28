# U00 — Document reconstruction feasibility spike

Status: Approved by the user on 2026-11-29; implemented. Original specification date: 2026-11-28. Measured results and limitations are recorded in [test-report.md](test-report.md).

## Objective

Measure whether supported PDF and DOCX resumes can be extracted, reconstructed, edited in permitted sections, and exported without altering protected content or silently discarding their design.

## Related PRD Requirements

FR-004, FR-005, FR-006, FR-023, FR-024, FR-030; PRD sections 7–9, 15, 17, 29.6 and Unit U00.

## Dependencies

No prior development units. Use Python with PyMuPDF for PDF inspection, python-docx for OOXML handling, and Playwright Chromium for HTML-to-PDF rendering. Use pytest/pytest-cov, Ruff and mypy for verification. Each dependency serves a purpose expressly identified in the PRD. Resolve and record actual versions during implementation; no dependency installation is part of this specification change.

## Functional Requirements

1. Build a standalone experiment in `experiments/document_feasibility/` with the five scripts named by the PRD and a minimal internal CDM. Do not build application services from later units.
2. Generate at least 20 synthetic fixtures, with an independent manifest of expected logical text, section order, protected text, style/layout metadata, and intended classification.
3. Preserve source files and original CDMs. Derive a separate working CDM for modifications.
4. Inspect geometry, reading order, font metadata, pages and tables. Report unsupported features explicitly.
5. Exercise one confirmed skill insertion and one approved summary replacement on each supported fixture. Compare every other section against the immutable baseline.
6. Reconstruct supported layouts as escaped HTML with no external resources. Export with Chromium to PDF and native OOXML to editable DOCX.
7. Reopen both outputs and validate approved content, protected content, section order, page count, clipping and layout metadata. Export success alone does not establish fidelity.
8. Record original/output visual comparisons and a supported-layout recommendation, including rejected categories and unresolved limitations.

## Non-Functional Requirements

Deterministic offline processing, synthetic data, no AI calls, no network fetches, no execution of document content, no secrets, bounded resource usage, and actionable failure results. This experiment is not a production upload security boundary.

## Inputs

Synthetic PDF/DOCX fixtures, their expected manifests, explicit sample edit approvals, and configurable inspection/rendering limits.

## Outputs

Minimal CDM snapshots; modified CDMs; HTML/PDF/DOCX outputs for supported fixtures; explicit unsupported results; machine-readable measurements; comparison images; `feasibility_report.md` and executed test reports.

## Data Contracts

See [contracts.md](contracts.md). These are experiment-local contracts, not the production CDM or API contract from later units.

## Implementation Tasks

See [tasks.md](tasks.md) and [plan.md](plan.md).

## Edge Cases

Scanned/image-only files, graphic-heavy pages, mixed reading order, sidebars, merged/nested tables, multi-page sections, unavailable fonts, long edits causing overflow, encrypted/corrupt files and malicious HTML/XML/hyperlinks.

## Security Requirements

Only synthetic fixtures; no external links are fetched. Escape all extracted text before HTML insertion. Deny browser network requests. Reject malformed, encrypted and over-limit inputs. Inspect DOCX archive expansion before parsing and reject DTD/entity declarations. Never modify protected text, including through a crafted edit target. Explicitly document that full hostile-file isolation belongs to later units.

## Unit Test Cases

Implement U00-T01 through U00-T10 exactly as mapped in [acceptance.md](acceptance.md), plus negative cases for unsupported input, unauthorized edits, escaping and overflow.

## Integration Test Cases

Run real extraction, edits, Chromium PDF generation, DOCX generation and output reinspection across all supported fixtures. No mocked renderer may satisfy export acceptance. Validate every unsupported fixture produces an explicit reason.

## Acceptance Criteria

See [acceptance.md](acceptance.md). Proposed numerical thresholds must be tested and reported; narrow the support recommendation when evidence fails them. Do not relax thresholds retrospectively to claim success.

## Out of Scope

U01–U34 implementation; Next.js UI; FastAPI; PostgreSQL; live AI providers; authentication; production session management; OCR implementation; unrestricted layout support. Scanned documents are represented in the corpus and must return an explicit OCR-required result.

## Definition of Done

Approved spec, complete fixture corpus, all mandatory tests executed and passing, relevant security/fidelity checks passing, lint/format/type checks passing, actual coverage recorded, all acceptance evidence reviewed, limitations documented, completion report updated. Stop before U01. No completion or support claims without evidence.
