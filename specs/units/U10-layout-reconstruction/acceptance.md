# U10 acceptance

| Gate | Verification |
| --- | --- |
| T01 single column | Ordered original block arrangement and actual PDF comparison |
| T02 two columns | Original column assignment, positions and reading order; actual U00 fixtures |
| T03 table | Exact rows/cells/widths retained, actual simple DOCX text render, appearance/pagination review explicit |
| T04 missing font | Safe disclosed fallback, arbitrary font text cannot become CSS |
| T05 custom margins | Exact page/margin metadata and flow CSS |
| T06 bullets | Exact source indentation, list/item/start structure, native marker uncertainty disclosed |
| T07 overflow | Actual Chromium overflow/overlap rejection; no clipping/shrinking workaround |
| T08 missing blocks | Full deterministic structure comparison rejects missing/forged blocks |
| T09 complex layouts | Explicit blocked structure; no generic-template fallback |
| T10 unchanged text | Exact logical CDM blocks and independently reopened source/output PDF text |
| U00 boundaries | <=3/4pt origins, <=0.5pt font, <=1pt page size, exact pages/text, drawing checks and visual review |
| Integrity/security | No original/working writes, no edit authority, source hashes/stale revisions checked, inert resources and cleanup |
| Tests/coverage | All mandatory regressions pass; backend >=80%, reconstruction >=90% combined measured coverage |

Actual results/limitations are recorded in test-report.md. U11 remains outside this assignment.
