# Layout reconstruction (U10)

The internal `app.reconstruction` adapter produces frozen editable page/block structures and inert HTML. It does not change either CDM snapshot, initialize a baseline, persist files, apply proposals, confirm reconstruction or grant edit permission. Public reconstruction/confirmation/editor/export endpoints and workflow jobs remain later units.

```python
from app.reconstruction.service import build_layout, validate_layout
from app.reconstruction.html import to_html
from app.reconstruction.renderer import render_layout
from app.reconstruction.fidelity import compare_pdf

layout = build_layout(document, analysis=optional_u09_analysis)
validate_layout(document, layout)
html = to_html(document, layout)
rendered = await render_layout(document, layout)
report = compare_pdf(document, layout, rendered, original_pdf_bytes)
```

`analysis` is optional. If supplied it must pass U09's recomputed source/revision validation; labels grant no permissions. A reconstruction is bound to document UUID, revision and full canonical digest. `validate_layout` recomputes the entire deterministic structure, including blocks, ordering, placements, page/style mapping and warnings; dropping or forging a block is rejected. Source SHA-256 is also verified before comparing original PDF bytes. Exceptions expose fixed sanitized codes without raw document text or browser details.

## Structure and supported boundaries

`EditablePage` retains the exact U05 Page metadata, columns and original typed CDM blocks, including nested table rows/cells and list items. `MappedStyle` retains every original Style and an explicit safe family/size mapping. All source runs, links and source anchors remain in those typed blocks. HTML renders links as inert text spans rather than active navigation. Page/section order and text are never inferred from a generic template.

For native PDF paragraphs with source geometry, positioned frames preserve original coordinates, page and column assignment. Frame width may extend into measured whitespace within the source column/page; fonts never shrink. Available Arial/Times New Roman/Courier New are mapped directly; Helvetica/Times/Courier aliases or unavailable names produce FONT_FALLBACK, with Arial/11pt as the disclosed unknown-family/size fallback. Actual browser/font metrics still need fidelity validation on the deployment host. Mixed size pages retain metadata but the current browser measurement route explicitly rejects them.

For simple native DOCX, flow pages preserve source paragraph/run formatting, spacing, indentation, table widths/rows/cells, ordered-list start values and unordered list structure. PAGINATION_UNVERIFIED, TABLE_APPEARANCE_UNVERIFIED and NUMBERING_UNVERIFIED expose information absent from the CDM (actual pagination, native table borders/padding and exact native numbering markers). Flow uses original page margins and column count; it is a structural review candidate, not verified Word-equivalent reconstruction. Prefer native package patching in the later DOCX export unit.

Images/assets without a reconstruction implementation, category-only content, unsupported source layouts/drawings, rotation, more than two columns, ambiguous/cross-column geometry, missing PDF geometry, PDF tables, merged/nested tables, DOCX stories and native page/section breaks are blocked explicitly. No preview omits those blocks silently. Low-confidence/OCR sources stay UNVERIFIED_SOURCE. Human correction/confirmation is not implemented here.

States are `candidate`, `needs_review` or `blocked`. All nonblocked plans have RENDER_REQUIRED. `confidence` is a conservative heuristic ceiling (0 blocked, at most 0.6 with review reasons, at most 0.9 otherwise, also limited by extraction confidence). It is not a measured accuracy probability or acceptance decision. `grants_edit_permission` is always false. Successful rendering does not change review state, approve facts or authorize edits.

## Real measurement and safety

Playwright **1.65.2** is the single new installed U10 dependency; its purpose is the architecture-approved real Chromium layout measurement. Provision its browser separately, from backend/:

```powershell
uv sync --frozen
uv run --frozen playwright install chromium
```

The container uses `playwright install --with-deps chromium` and installs shared browser binaries in `/opt/playwright` readable by the unprivileged application user. Linux must allow Chromium's sandbox; this implementation does not disable it to work around host restrictions. Windows verification can use an installed Chrome/Edge via the explicit developer-only `executable_path` argument; never accept that argument from resume content or a public request. Tests accept `TEST_RECONSTRUCTION_CHROMIUM`, otherwise locate installed Chrome/Edge on Windows; unconfigured Linux uses provisioned managed Chromium. Missing browsers fail integration tests rather than skipping them. Browser installation is a setup action, not a runtime download.

Backend CI pins Ubuntu 24.04 and uses its installed `/usr/bin/google-chrome` through `TEST_RECONSTRUCTION_CHROMIUM`. It installs required libraries/fonts with `playwright install-deps chromium` and runs `uv run --frozen python -m scripts.check_renderer` before pytest. The fixed-synthetic-content preflight exercises the production renderer and reports native launch failures without processing a resume. Ubuntu's AppArmor profile permits the installed Chrome sandbox; downloaded developer/headless builds can be denied user namespaces, as described in [Chromium's sandbox documentation](https://chromium.googlesource.com/chromium/src/+/main/docs/security/apparmor-userns-restrictions.md). No `--no-sandbox`, global AppArmor change or skipped fidelity test is used.

HTML escapes all text/IDs and generates CSS only from validated numeric fields or allowlisted fonts/enumerations. CSP denies all resources/scripts/forms/base URLs; browser JavaScript is disabled, service workers/downloads are disabled and every network route is aborted. Only a fixed trusted bounds-measurement program is evaluated. Chromium runs in an isolated ephemeral context with its sandbox enabled and is closed on success/error/timeout/cancellation. Measurement returns an internal in-memory PDF for comparison; it does not publish or save it.

Default limits: 20 seconds for the entire browser operation (configurable up to 60), 4 MB HTML, 10 MB measured PDF, 6,000 CDM model nodes, 60 million aggregate square points. Fidelity comparison caps source/output at 10 MB, 100 pages, 3,000 spans/words per page and six million pixels per 144-DPI comparison canvas, checked before raster allocation. CDM budgets remain authoritative. Browser RSS is not given a new OS-level job quota in U10; job isolation/concurrency admission remains future worker integration. Do not expose the raw renderer as an unrestricted endpoint.

DOM text bounds are measured against actual pages and each other. Overflow/overlap blocks the result; no overflow clipping or font shrinking hides it. Reopened output comparison checks exact normalized logical text, page count, <=1pt page dimensions, source/output drawing counts, text origins (3pt single-column, 4pt multicolumn/multipage), <=0.5pt font-size differences and visible word bounds/overlaps. Normalization joins line-wrap/newline transport and strips per-block outer whitespace only; internal words/spaces are not rewritten. Duplicate source spans are matched by occurrence rather than set membership.

Raster statistics use 144 DPI, top-left alignment and white padding. They supplement the gates without a universal pixel-similarity threshold. `FidelityReport.visual_review_required` always remains true; automated geometry is not visual/user approval. No original is overwritten, and diagnostic output grants no authority to modify protected content. Unsupported layouts must use review or a supported alternative.

See [U10 specification](../specs/units/U10-layout-reconstruction/spec.md) and [actual test report](../specs/units/U10-layout-reconstruction/test-report.md) for corpus results and retained Docker/Linux verification limitations.
