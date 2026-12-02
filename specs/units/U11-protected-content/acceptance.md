# U11 acceptance gates

| Gate | Verification |
| --- | --- |
| T01 unchanged experience | Canonical representation/checksum and independent completed validation pass |
| T02 job title | Proposed and completed changes blocked |
| T03 company | Proposed and completed changes blocked |
| T04 employment date | Proposed and completed changes blocked |
| T05 remove bullet | Ordered list removal blocked |
| T06 fabricated achievement | Inserted protected statement blocked |
| T07 font size | Bounded allowed change passes; extreme/hiding changes rejected |
| T08 spacing | Bounded paragraph spacing passes without changing protected digest |
| T09 education | Proposed and completed edits blocked |
| T10 protected order | Reordered statements/sections blocked |
| T11 frontend flags | Invalid editable fields and changed section policy cannot bypass server locks/mode |
| T12 Unicode/whitespace | Exact differences retained and mutations blocked; no normalization loss |
| Additional security | Nested/shared targets, hidden runs, sources/assets/provenance, stale/forged intents and corrupt state fail closed |
| Ownership/concurrency | Actual PostgreSQL wrong-owner/mode/inactive/baseline/stale-read checks; no candidate writes |
| Compatibility/fidelity | Committed U05 checksums identical, native U10/U00 regressions pass, actual parser/protection/render integration |
| Quality | All mandatory tests pass without skips, backend >=80%, protection 100% measured statements/branches per PRD 31.4 |

Actual results belong in test-report.md. Protection checks are not proposal approval or patch application. U12 and U22 are outside this assignment.
