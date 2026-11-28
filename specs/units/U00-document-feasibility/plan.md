# U00 implementation plan

Status: approved 2026-11-29; execution complete. See the test report for actual results and support exclusions. The corpus table below records the initial hypotheses, not the final support decision.

1. Obtain approval for this U00 scope, contracts, corpus and acceptance gates.
2. Inspect available Python/Chromium tooling and create an isolated reproducible experiment environment. Record dependency versions and commands.
3. Generate synthetic fixtures and expected manifests before extraction logic. Review that expected text is independent of parser output.
4. Define experiment-local CDM and result types. Write the mandatory tests and negative cases alongside the functionality.
5. Implement PDF and DOCX extraction; classify unsupported features conservatively and retain source geometry/style references.
6. Implement immutable-baseline reconstruction, explicitly approved edits, protected-text validation and escaped HTML rendering.
7. Implement real Chromium PDF and native DOCX generation; reinspect outputs and block invalid exports.
8. Run unit, integration, security and fidelity suites; collect visual comparisons and coverage; run lint/format/type checks over the experiment.
9. Write measured support matrix, limitations, recommendation and test report. Stop for review before U01.

## Proposed fixture corpus

| Family | Count | Variations | Initial hypothesis, not a support claim |
| --- | ---: | --- | --- |
| Single-column text PDF | 4 | simple, bold headings, bullets, dense text | Candidate |
| Two-column text PDF | 3 | equal columns, unequal columns, full-width header | Candidate; reading order must pass |
| Sidebar PDF | 2 | left sidebar, right sidebar | Evaluate; may be unsupported |
| Table-based DOCX | 3 | simple grid, borderless grid, merged cells | Simple grids candidate; merged cells evaluate |
| Multi-page PDF/DOCX | 4 | two PDFs and two DOCX files, continued experience | Candidate; pagination must pass |
| Scanned PDF | 2 | image-only, degraded scan | Explicit OCR required; no OCR implementation |
| Graphic-heavy PDF | 2 | overlay graphics, text in shapes | Evaluate; fail closed when unreconstructable |
| **Total** | **20** | Synthetic identities and content only | All fixtures must receive a measured result |

## Intended experiment artifacts

`experiments/document_feasibility/`: `extract_pdf.py`, `extract_docx.py`, `reconstruct.py`, `export_pdf.py`, `export_docx.py`, experiment-local models, fixture generator, manifest, tests, documented commands and `feasibility_report.md`.

Comparison images and generated exports go in a clearly identified artifact directory. Record which outputs are reproducible/generated versus golden expectations. Dependencies and artifact sizes must remain bounded.
