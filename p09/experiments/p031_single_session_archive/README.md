# P031 historical archive prototype — ISOLATED ONLY

Status: **ISOLATED_PROTOTYPE_TEST_PASS / FUTURE_LIVE_GATE_B_HOLD**.

This is a targeted experiment for the sole preserved unconfirmed session. It is not installed, is not integrated with product payload, and cannot open the production database name. No primary Chrome, live IndexedDB, Maya, Bridge, receiver lookup, model capture or import was used.

## What was tested

A true headless Chrome 156 IndexedDB test authenticated the existing private backup body, reproduced the complete two-store schema1 state in fresh owner-private loopback databases, reopened it and matched the pinned whole-database and protected-row digests. The original has one session and zero chunks; the preserved `bytes` property is undefined. This does not recover missing source GLB or establish the historical receiver result.

One readwrite transaction spans both existing stores. A bounded request loop retains the transaction; all later put/add/read requests are scheduled inside an IndexedDB request success callback. Complete-state and row hashes, schema, status observations and fresh idle guards must match. The transaction replaces only the exact original row with `archived_unresolved` / `UNRESOLVED_HISTORICAL_IMPORT` and appends an audit **row** to the existing sessions store. It preserves linked chunks. No store or schema migration is performed.

Only the experimental policy can treat the independently pinned valid tombstone plus archive witness as nonblocking. It never lists archival rows for GC. Missing/forged receipt evidence, a modified tombstone or witness, and unknown archival evidence remain blocking. The accepted production controller was explicitly tested and still treats these experimental phases as blocking. Future product policy wiring is **NOT IMPLEMENTED / NOT DEPLOYABLE**.

The original session ID is permanently denied confirm/chunk/cancel/replay/create by the proposed archive-denial helper, including after restoration. An unrelated new session is not denied merely because it has a new-work witness; normal P03 authorization remains separate. One simulated new review first requires the exact full post-archive database hash (including every chunk and foreign row), preserves the archive/witness and invalidates reverse CAS. Orphan chunks or foreign sessions reject admission without mutation. This bounded prototype conservatively stops after that new-work witness; it does not implement a complete ongoing import scheduler or GC service.

## Restore and its limits

Reverse CAS requires the exact expected post-archive whole database, original sealed backup, independently pinned receipt, original status and fresh idle boundary. New work, foreign rows, changed chunks, payload/metadata drift and status drift all refuse without replacing the newer state.

Restore reproduces the **exact original row and linked chunks**, with original phase `unconfirmed`, attempts and non-retry behavior. It keeps the archive witness and appends a restore witness. Therefore the final whole database intentionally differs from the original by two audit rows; this is not a claim of whole-DB rollback or erased history.

The private original backup is only read. It is not rewritten, copied into public evidence or destructively removed. Clone profiles holding actual-shaped records remain under the owner+SYSTEM-only private runtime directory and must not be published. Application-level evidence hashes and append-only policy are not physical immutability against the owner or a privileged extension process.

## storage.session boundary

Chrome storage.session and IndexedDB have no joint atomic transaction. Here the original presence/value is represented by the sealed typed status fixture; tests exercise exact typed hashing and before/inside/precommit/postcommit observations, **not real Chrome storage.session CAS**. The prototype never writes a status value.

A precommit change aborts the IDB transaction. A postcommit status or idle change produces HOLD with a forensic receipt whose `boundaryVerified` is false. That receipt cannot authorize nonblocking policy or new work; no automatic restore or status overwrite occurs. A full grant is issued only after successful post-boundary checks. Even this is not an atomic cross-API CAS and cannot replace an independently enforced quiescent lifecycle boundary in a future approved implementation.

## Evidence and reproduction

- `TEST_RESULTS.json`: 11 positive/negative test groups in real Chrome IndexedDB, with sanitized counts/hashes only.
- `archive_prototype.js`: primary-name hard fence, exact target/body/DB/row pins, transactional archive/restore, experimental policy.
- `browser_tests.js`: actual-shape and richer synthetic typed/binary reopen tests; row/chunk/foreign/new-work/status drifts; forged pin, missing witness, altered tombstone, current-product unknown-phase blocking; postcommit HOLD cannot grant new work.
- `state_codec.js`: exact copy of the accepted preserve-backup codec.
- `prepare_private_runtime.ps1`: creates only a fresh local owner+SYSTEM private directory; never changes existing ACLs.
- `run_browser_tests.py`: requires explicit `--backup`, `--controller` and `--chrome` paths. Run after private runtime preparation, in an environment with Playwright. No credentials or paths belong in public reports.

## Exact conditions for future separate owner Gate B

1. Obtain separate explicit owner approval for a concrete reviewed experimental candidate. Current Gate A / activation approval does not authorize archive mutation.
2. Freeze and independently review the codec, apply/reverse code and private backup receipt pins; prove actual backup readability and exact restore again. Do not apply this clone-only helper to primary.
3. Establish fresh process/profile/document identity and an independently enforced no-transfer/no-receiver-inflight quiescent boundary. Treat missing receiver identity as unknown; do not infer a successful import or cancellation.
4. Match the sole target row, full schema/keys/typed values/chunks, database digest and exact current expected status. Any mismatch, including browser lifecycle status loss, is HOLD and requires a freshly reviewed prestate; never reset or overwrite status to make it match.
5. Prepare explicit nonblocking-but-non-GC product integration, old-ID operation denial, immutable/private original evidence and append-only witness validation. Current installed unknown-phase blocking must not be weakened generically.
6. Rehearse the one-session transition and reverse CAS in a fresh owner-private clone using those exact candidate bytes. New work or status/foreign drift must leave the newer state intact.
7. Publish sanitized evidence and receive an independent review. Only then may the owner separately authorize a bounded live archive. This report does not grant that permission.
