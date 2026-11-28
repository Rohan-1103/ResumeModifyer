# U00 proposed experiment contracts

Status: approved 2026-11-29; implemented for the experiment. Production contracts remain assigned to later units.

Implementation notes: frozen `CDM`, `Page` and `Block` records preserve text, style and geometry. DOCX anchors encode paragraph or table/body/row/cell/paragraph identity, retaining table order through the immutable source package. This minimal representation does not implement the full production CDM. Extraction `supported` means eligible for an experimental reconstruction trial; only a final `supported_fixture_only` evidence result establishes that the particular fixture passed both formats and visual review. Exporter paths identify candidates; application download authorization is outside U00.

## Fixture manifest

Each entry contains a stable fixture ID, relative input path, source format, layout family, expected page count, expected section/reading order, exact logical text per section, protected section IDs, expected style/geometry landmarks and initial support hypothesis. IDs and expected results must not be inferred from the extraction under test.

## Minimal CDM

- Document: schema version, source format/hash, revision, pages, styles, ordered sections and reconstruction warnings.
- Page: dimensions in points, margins, column geometry and source page index.
- Section: stable ID, conservative section type, original heading, ordered blocks and protection flag. Unknown sections default to protected.
- Block: stable ID, paragraph/list/table type, exact logical text, style reference, page/bounding box and source reference. Tables retain row/cell ordering and geometry.
- Style: family, size, weight, color, alignment and spacing when extractable; unavailable metadata is explicitly marked.

Original snapshots are immutable. Edits return a new working document and do not mutate the source or baseline.

## Extraction result

`status`: `supported`, `needs_review`, `unsupported` or `invalid`.

Include fixture ID, optional CDM, reason codes, warnings, extracted features and measured reconstruction evidence. Confidence must not be invented; report available component measurements with their methodology. `needs_review`, `unsupported` and `invalid` are ineligible for successful automatic export in this spike.

Example reason codes: `OCR_REQUIRED`, `AMBIGUOUS_READING_ORDER`, `UNSUPPORTED_GRAPHICS`, `UNSUPPORTED_TABLE`, `FONT_SUBSTITUTION`, `ENCRYPTED_INPUT`, `INVALID_DOCUMENT`, `LIMIT_EXCEEDED`.

## Sample edit

Contains target section/block ID, baseline revision/hash, operation (`add_skill` or `replace_summary`), proposed text, explicit approval, and explicit skill confirmation for skill additions. Only technical-skills and summary sections are eligible. Reject unapproved, unconfirmed, stale or protected-target operations with no partial mutation. This is a deterministic harness, not an AI generation service.

## Export result

Include source/working revision and hashes, format, path only when valid, output text/protected-text checks, page counts, clipping findings, style/geometry measurements and warnings. Failure returns an explicit reason and no successful export result. Output validation must compare against expected working content, not just successful file creation.

## Initial experiment limits

10 MB source file; 10 pages; DOCX maximum 1,000 ZIP entries, 50 MB total uncompressed content, and 100:1 member expansion ratio; 60-second per-fixture processing timeout. These are proposed spike limits, configurable and distinct from production security guarantees.
