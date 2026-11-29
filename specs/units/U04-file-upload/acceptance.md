# U04 acceptance

| ID | Assertion |
| --- | --- |
| U04-T01 | Valid synthetic text PDF admitted with exact private bytes/digest/pages |
| U04-T02 | Valid DOCX admitted with archive/XML checks and explicit pagination/layout warnings |
| U04-T03 | Executable renamed PDF rejected by signature |
| U04-T04 | Declared and streamed overflow rejected without active record/partial bytes |
| U04-T05 | Empty file rejected |
| U04-T06 | Corrupt/encrypted/unsafe documents rejected with safe errors |
| U04-T07 | DOCX expansion/ratio/entry-count bombs rejected before unbounded extraction |
| U04-T08 | Traversal filename cannot escape opaque private storage |
| U04-T09 | Confirmed replacement removes dependent context/old bytes after commit and preserves JD |
| U04-T10 | Failed validation leaves original workspace/bytes unchanged |
| U04-T11 | Other-session original cannot be selected/read; no public path exposed |
| U04-T12 | Storage/commit failure leaves no active orphan and compensates new bytes |

Also test stale/concurrent replacement, reset file deletion, durable cleanup retry, immutable storage/symlink rejection, pending CDM guards, initialized-original immutability, worker bounds, MIME/content encodings, hostile ZIP/XML/PDF actions, real PostgreSQL migration lifecycle and all relevant U00–U03 regressions. No mandatory skipped/failing case permits completion.
