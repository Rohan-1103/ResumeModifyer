# Resume Modifier

AI-powered resume tailoring and ATS analysis, developed sequentially from the supplied PRD.

Current stage: **U00 feasibility prototype implemented and verified.** Application development has not started; U01 requires separate approval.

The experiment evaluated 20 synthetic fixtures: 14 passed both export formats and visual review; 6 were excluded. All 80 tests passed. Python statement coverage is 84.94%, with 100% for the edit/protection guards. These results establish a limited feasibility boundary, not arbitrary-document support.

- [Measured feasibility report](experiments/document_feasibility/feasibility_report.md)
- [Run the standalone experiment](experiments/document_feasibility/README.md)

- [Original requirements](docs/PRD.md)
- [Architecture specification](docs/ARCHITECTURE.md), extracted from Part B of the PRD
- [Project constitution](specs/constitution.md)
- [Agent development rules](AGENTS.md), extracted from section 39 of the PRD
- [U00 specification](specs/units/U00-document-feasibility/spec.md)
- [U00 implementation plan](specs/units/U00-document-feasibility/plan.md)
- [U00 acceptance gates](specs/units/U00-document-feasibility/acceptance.md)
- [U00 status report](specs/units/U00-document-feasibility/test-report.md)

U00 was approved on 2026-11-29. U01 and later units must not begin automatically. Scans, graphic-heavy pages, merged tables and bordered-table PDF reconstruction remain outside the demonstrated support boundary.
