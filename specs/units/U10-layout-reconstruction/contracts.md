# U10 contracts

Executable contracts: `backend/app/reconstruction/contracts.py`, `service.py`, `html.py`, `renderer.py` and `fidelity.py`. See [usage and limits](../../../docs/RECONSTRUCTION.md).

- `build_layout(Document, optional SectionAnalysis) -> Reconstruction`: validate/copy source; return source/revision/digest-bound page metadata, original typed blocks, safe style mappings, placements, reasons and heuristic confidence. Literal false edit authority; no source mutations or persistence.
- `validate_layout(Document, Reconstruction)`: full deterministic comparison; stale revisions, altered sources and missing/forged blocks/styles/order fail with STALE_OR_INVALID_RECONSTRUCTION.
- `to_html(Document, Reconstruction) -> str`: reject blocked/invalid plans, escape untrusted text, preserve structure with inert links and resource-denying CSP.
- `render_layout(Document, Reconstruction, developer executable_path, RenderLimits) -> RenderedDocument`: actual offline sandboxed Chromium, measured clipping/overlap validation, bounded in-memory comparison PDF. Fixed failure codes and browser cleanup. No file/endpoint/export lifecycle.
- `compare_pdf(Document, Reconstruction, RenderedDocument, original bytes) -> FidelityReport`: verify immutable source hash and digest binding; compare reopened text/pages/font/position/drawings and raster statistics using U00 limits. Report never supplies approval/edit permission; visual review remains required.

Frozen results use existing CDM types rather than a second document model. Exact source blocks include every nested run/row/cell/item and link metadata; unsupported content is blocked, never silently dropped. Supported PDF fixture evidence does not establish universal layouts, new font availability or Word-equivalent DOCX flow. No schema, migration, repository, public API or approval contract changes.
