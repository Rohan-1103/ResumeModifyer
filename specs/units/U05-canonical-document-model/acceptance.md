# U05 acceptance

| ID | Required assertion |
| --- | --- |
| U05-T01 | Independent PDF/DOCX producer examples validate using the shared schema |
| U05-T02 | Missing required fields reject with sanitized boundary errors |
| U05-T03 | Duplicate section/global node IDs reject |
| U05-T04 | Invalid style references reject, including nested runs/cells/lists |
| U05-T05 | Invalid page sizes/margins/columns/source boxes reject |
| U05-T06 | Nested tables/spans and all supported blocks serialize without loss |
| U05-T07 | Unicode, combining characters, RTL, emoji and whitespace preserve exactly |
| U05-T08 | JSON round trip is equivalent and repeated canonical bytes/digests stable |
| U05-T09 | Unsupported versions explicitly reject; no implicit prototype migration |
| U05-T10 | Baseline/child/style-map mutation prevented; working copies detached; originals immutable in PostgreSQL |

Also verify unsafe model copies, dangling/cross-document references, invalid table grids, safe links, strict finite numbers, duplicate JSON keys, byte/node/depth budgets, no sensitive validation echoes, immutable source binding, repeated/concurrent initialization and transaction rollback. Run existing backend/frontend/U00 regressions, lint/types/coverage and JSON Schema generation checks. Stop before PDF parsing.
