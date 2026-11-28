# U00 document reconstruction feasibility report

Date: 2026-11-29. Decision: **bounded reconstruction is feasible; unrestricted PDF support is not established.**

Fourteen of 20 synthetic fixtures passed exact logical text/protected-content checks, both export formats, original geometric tolerances and visual review. Six are explicitly excluded. This is a deliberately small synthetic corpus, including intentionally unsupported inputs; 14/20 is not a real-world upload success rate.

## Measured support matrix

| Fixture IDs | Count | Extraction | Both-format reconstruction decision |
| --- | ---: | --- | --- |
| single_01–04 | 4 | Exact text/order | Pass for these fixtures |
| two_column_01–03 | 3 | Exact column-major order | Pass for these fixtures |
| sidebar_01–02 | 2 | Exact left/right sidebar order | Pass for these fixtures |
| table_01 | 1 | Exact table content/order | Excluded: HTML/PDF reconstruction loses borders |
| table_02 | 1 | Exact borderless table content/order | Pass for this fixture |
| table_03 | 1 | Merged-cell layout flagged | Unsupported table; no export |
| multi_pdf_01–02 | 2 | Exact text/order, two pages | Pass for these fixtures |
| multi_docx_01–02 | 2 | Exact text/order, two pages | Pass for these fixtures |
| scan_01–02 | 2 | Image-only | OCR required; no export |
| graphic_01–02 | 2 | Drawing/rotation flags | Unsupported graphics/reading order; no export |

The extraction status `supported` means a candidate for the experiment. Final `supported_fixture_only` requires successful export measurements and visual review. No generic template is substituted for unsupported layouts. The bordered table is rejected at the final reconstruction gate despite readable, text-complete files.

## Fidelity measurements

All 15 reconstruction candidates retained exact original/working protected section text; every candidate's extracted logical text matched its independent manifest. Baseline and edited PDF/DOCX candidates were generated and reopened for all 15. Fourteen fixtures met the combined layout boundary, yielding 56 accepted fixture exports across baseline/modified versions and both formats.

| Baseline family | Largest text-origin shift, PDF | Largest text-origin shift, Word-rendered DOCX | Largest font-size difference, PDF / DOCX |
| --- | ---: | ---: | ---: |
| Single-column PDFs | 1.535 pt | 0.930 pt | 0.005 / 0.040 pt |
| Two-column/sidebar PDFs | 1.535 pt | 0.930 pt | 0.005 / 0.040 pt |
| Multi-page PDFs | 1.535 pt | 0.930 pt | 0.005 / 0.040 pt |
| Borderless table/multi-page DOCX | 1.374 pt | 0.000 pt | 0.045 / 0.000 pt |

The original 3 pt single-column and 4 pt other-layout limits, 0.5 pt font-size limit, 1 pt page-size limit and exact baseline page counts were retained. There was no page-count growth or protected-text clipping/overlap in the accepted outputs. DOCX frame exports can wrap the longer approved summary differently from the PDF export; this was visible, readable and did not overlap protected text or change pages.

Raster comparisons use 144 DPI, top-left registration and white padding for sub-point page-rounding differences. Raw PNGs are retained. For single_01, PDF mean absolute channel difference was 2.742582/255 and 1.7699% of channels differed by more than 10; Word DOCX values were 2.327925/255 and 1.5507%. These are rendering differences, not content similarity scores. Geometry, content, drawing preservation and visual review are the acceptance gates; a universal pixel-similarity cutoff is not asserted from this corpus.

The bordered-table source had 25 drawing objects; the HTML-derived PDF had zero. Its raster difference alone was small (1.758052/255), illustrating why a pixel average must not override a lost design feature. The native DOCX preserved all 25 objects and had zero raster difference in baseline comparison. Combined support remains excluded until the PDF route preserves table borders.

Poppler rendered 95 pages from 75 source/baseline/modified PDFs, including Word-rendered DOCX outputs. Every page was visually inspected. No clipping, overlapping text, broken glyphs or unintentional missing text was observed in the accepted fixtures. Missing table borders were confirmed in the rejected case. Image hashes and decisions are in [evidence/review-index.json](evidence/review-index.json).

## Extraction and reconstruction limits

- Only the authored fixtures and their measured geometry are demonstrated. Column inference uses a clear central gutter; arbitrary mixed columns, unconventional section headings and ambiguous layouts are unproven.
- PDF metadata retains line geometry, size, weight and color. Helvetica is rendered using Arial; this substitution is disclosed and its drift measured. Other fonts and inline style mixtures fail conservatively. PDF margin values are an experiment default (36 pt), not a general margin inference engine.
- DOCX paragraphs and table cells retain native source anchors and table order. Native export patches eligible text in the original package. The minimal CDM is not the production schema and does not implement general images, hyperlinks, list semantics or nested tables.
- DOCX geometry is first estimated and then measured from a real Word rendering before HTML reconstruction. This dependency is Windows-specific; Linux document rendering and a production pagination strategy remain unresolved.
- Bordered tables, merged/nested tables, images, drawings, scans, rotation and rich unsupported layouts do not receive automatic support. OCR is intentionally deferred to U08.
- Positioned frames are editable native Word text, but freeform editing/reflow and editor pagination fidelity are not established by U00. Long edits are blocked on detected overflow rather than silently shrinking fonts.
- File/ZIP/XML checks and timeout bounds are a spike boundary, not production hostile-file isolation. The corpus runner has a 60-second worker limit; resource quotas, process-tree cleanup after crashes, full PDF malware isolation and service ownership remain later-unit work.
- Source hashes and frozen CDMs protect the baseline. Sample edits require explicit approval and skill confirmation; unknown/protected targets, stale revisions and overwritten original files are blocked. This deterministic harness does not implement AI factual validation, production approval persistence or private HTTP endpoints.

## Verification and environment

Final pytest run: **80 passed in 54.18 seconds**, no failures/errors/skips. The suite includes all U00-T01–T10 cases, invalid/encrypted input, archive expansion and encoded XML entity attacks, HTML/CSS injection, protected-target/export tampering, source immutability, stale revisions, overflow, real Chromium export, real Word table roundtrip and geometry regression checks.

Statement coverage: **84.9438202247191% (756/890)**, excluding tests and including experiment CLI/helpers. Edit/protection guards and source validation: **100% each**. Ruff lint, Ruff formatting (22 Python files) and mypy (15 source files) passed. [evidence/tests.xml](evidence/tests.xml) and [evidence/coverage.json](evidence/coverage.json) contain the executed results. There is no application backend/frontend coverage yet.

Verified environment: Python 3.12.14; PyMuPDF 2.2; python-docx 1.2.0; Playwright 1.65.2; Chrome 157.0.8103.79; Microsoft Word 16.0 build 16.0.20625; Poppler 26.11.0. [requirements.lock.txt](requirements.lock.txt) records the Python dependency set. The prescribed packaged DOCX renderer was attempted and could not locate LibreOffice; the approved specification's real Word renderer alternative supplied the visual evidence. Initial sandbox/tool setup failures and a table-validation regression were corrected before the passing final run.

## Recommended V1 boundary and handoff

Start production support conservatively with text-based single-column PDFs and simple native DOCX layouts using verified fonts and section structure, subject to per-document text, protected-content, geometry and export validation. Keep two-column/sidebar and borderless-table handling behind explicit layout classification and review until a broader independent corpus establishes the parser's boundaries. Require a DOCX alternative or review for unsupported PDFs; do not promise unrestricted reconstruction.

Prefer native DOCX patching when a DOCX source exists. Revisit a Word/LibreOffice conversion route for PDF generation from such sources before implementing generic table reconstruction. Add real or consented fixtures, diverse typography, languages, denser layouts and adversarial pagination in the relevant later units. The geometric limits above are the initial regression boundaries; raster statistics supplement them and need broader calibration.

U00 establishes a limited feasibility result. U01 and later units have not started and require user approval. The application, hosted AI providers, OCR, PostgreSQL, sessions and production exports are not implemented by this experiment.
