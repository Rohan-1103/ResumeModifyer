# U02 acceptance

| ID | Required real PostgreSQL assertion |
| --- | --- |
| U02-T01 | Session persists and round-trips timezone timestamps and token hash |
| U02-T02 | Resume belongs to the correct session; scoped reads deny other owners |
| U02-T03 | Missing foreign key and cross-session resource links rejected |
| U02-T04 | Duplicate active resume rejected; inactive history permitted |
| U02-T05 | Duplicate active workflow rejected; inactive history permitted |
| U02-T06 | Document revision increments atomically; stale/concurrent writes conflict |
| U02-T07 | Transaction failure rolls back all writes; success commits |
| U02-T08 | Session deletion cascades through every owned entity |
| U02-T09 | Session deletion preserves shared demo JD |

Also verify original immutability through direct SQL and ORM, custom/demo ownership rules, invalid statuses/versions, migration rollback/reapply, metadata drift, safe engine settings and U01 regressions. PostgreSQL tests are mandatory and must not silently skip. No document processing changed: retain U00 regression results and run its suite where available.
