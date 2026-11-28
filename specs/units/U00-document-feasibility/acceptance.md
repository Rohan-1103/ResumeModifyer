# U00 proposed acceptance gates

Status: approved 2026-11-29; measured against the original thresholds. All mandatory tests pass. Fourteen fixtures meet both format gates and visual review; six are explicitly excluded. See [test-report.md](test-report.md) and the feasibility report for the limited support decision.

## Mandatory test mapping

| ID | Scenario | Required assertion |
| --- | --- | --- |
| U00-T01 | Single-column PDF | All expected logical text extracted in correct order |
| U00-T02 | Two-column PDF | Independently defined reading order matches extraction |
| U00-T03 | Table-based DOCX | Every cell and its row/column order preserved |
| U00-T04 | Basic reconstruction | Page size, margins, block positions and style metadata retained |
| U00-T05 | Sample skill addition | Explicitly confirmed/approved skill appears only in target section |
| U00-T06 | Summary modification | Only approved summary changes; all other section text identical |
| U00-T07 | Experience comparison | Exact logical text and checksum equality before/after edits and export |
| U00-T08 | PDF generation | Real Chromium output opens, contains all approved text and passes clipping checks |
| U00-T09 | DOCX generation | Output opens with editable native text, correct table structure and approved content |
| U00-T10 | Unsupported layout | Explicit unsupported/review reason; no silent template substitution |

## Proposed fidelity thresholds

All supported fixtures require 100% expected logical text preservation, exact protected logical-text equality, correct section order, no omitted approved edits, no duplicated text and zero clipped/overlapping text. Normalize only documented transport artifacts (line endings, PDF line-wrap joins); retain raw extraction and do not normalize away meaningful changes.

Measure baseline reconstruction separately from edited exports so intended edits do not count as regressions. Rasterize original and baseline PDF at a fixed 144 DPI. Record image differences and reviewed side-by-side comparisons for each fixture. Proposed geometry limits:

| Layout | Page size tolerance | Landmark displacement | Font size deviation | Baseline page count |
| --- | --- | --- | --- | --- |
| Single-column | 1 pt per dimension | At most 3 pt | At most 0.5 pt | Exact |
| Two-column/sidebar | 1 pt per dimension | At most 4 pt; column order exact | At most 0.5 pt | Exact |
| Simple DOCX tables | 1 pt per dimension when rendered | Cell/column edges at most 4 pt | At most 0.5 pt | Exact when measurable |
| Multi-page | 1 pt per dimension | At most 4 pt; page/section order exact | At most 0.5 pt | Exact |

These are proposed engineering gates, not established visual fidelity results. Record raster difference statistics; calibrate any pixel-similarity cutoff from observed layout-specific rendering variance rather than claiming an arbitrary universal threshold.

DOCX visual comparison requires an available real DOCX renderer (such as Word or LibreOffice), with renderer/version recorded. If unavailable, report that gate as unverified; native OOXML validity alone cannot establish DOCX visual fidelity. Do not mark the complete unit PASS while required evidence is missing.

Long edits may require reflow. Report every page-count change, block export on protected-text clipping, and never shrink fonts silently to force a pass. Font substitutions must be reported and measured; downgrade the support classification if thresholds fail.

## Additional security and regression gates

Test HTML injection, external-resource denial, malformed/encrypted documents, archive expansion limits, unauthorized/protected-target edits, unconfirmed skills, stale revisions, immutable baselines and overflow. Run the complete experiment suite after parser/reconstruction changes. No live AI or production personal data.

## Evidence and decision

The final report must identify all 20 fixtures, actual results per format, failures, unsupported cases, comparison artifact paths, dependencies, exact executed commands and measured coverage. Run Ruff lint/format and mypy over the experiment; measure at least 80% overall Python coverage and 100% coverage of the small experiment edit-authorization/protected-content guards, while recognizing this does not replace behavioural tests.

Recommend a conservative V1 support boundary based on measured outcomes. Failure to establish reliable reconstruction prohibits unrestricted PDF support. Do not automatically start U01; the user reviews the evidence and next-unit scope.
