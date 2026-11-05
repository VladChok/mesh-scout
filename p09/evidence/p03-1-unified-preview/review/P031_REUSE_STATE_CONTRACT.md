# P03.1 independent reuse and state-security advisory

**SOURCE_REUSE_ADVISORY_NOT_IMPLEMENTATION_APPROVAL**

Issue #25 was read in full through GitHub (no issue comments at inspection). Existing review-controller/store/ui/content/DirectBridge source was read. No source, installed state, browser, Maya, ACL, scene or receiver action was changed. The missing root AGENTS.md was checked; the supplied Structura-only Coordinator rule does not apply to Mesh Scout.

## Reuse boundary

Route Advanced Preview to the same trusted P03_REVIEW_START used by the existing primary button only when the currently selected target is Maya, engine is Ripper, and current-scene model is selected. Preserve quick send, Basic, Blender and explicit Network/direct-file behavior. Reuse the full vendor viewer and selected-byte staging; do not alter vendor bytes absent a demonstrated defect. One Preview action must not cause two captures, an implicit download, a receiver check or model I/O.

## State contract

| Stored state | Safe resume | Safe popup cancel | New capture |
| --- | --- | --- | --- |
| arming without bound document/review tab | Show preparing; no invented destination | Explicit pre-import cancellation under atomic phase check | No |
| bound arming/capturing | Focus exact source tab/document and existing overlay after session probe | Explicit pre-import cancellation | No |
| transferring/assembling | Show transfer/validation; focus existing source/review when verified; never request capture again | Explicit pre-import cancellation | No |
| staged | Focus existing extension review.html with the same session and staged SHA; never restage | Explicit cancellation under atomic phase check | No |
| held with native confirmed rollback PASS | Resume the same trusted Review; preserve attempted modes and no-repeat guards | Explicit cancellation, no receiver call | No |
| importing | Protected HOLD; show same session/known actual job metadata | Popup must not clear or implicitly cancel import | No |
| unconfirmed/cancelling | Protected HOLD indefinitely, including worker interruption and expired timestamps | No new popup cancellation/clear/retry | No |
| cancelled/done/expired nonprotected | Show terminal/expired truthfully | No destructive cleanup required from status | Existing safe store.create disposal rules only |

The store.create transaction remains the final overlap guard. Protected states are not made disposable by TTL, bridge.busy false, a closed tab, navigation, a worker restart, a second click or a local error. Explicit navigation invalidation during import must retain existing guarded uncertainty semantics.

## Trusted command shape and privacy

Use trusted popup-only STATUS/RESUME and, if required, explicit CANCEL_PREVIEW. Never accept these controls from a page/content sender. MAIN may contribute selected bytes, not authorization. Safe metadata is a whitelist such as session UUID, phase, code, known receiver job UUID, attempts and capability booleans. Exclude URLs/origins, bytes, wireRid, documentId, tokens and unfiltered result text/selection names. Metadata must not trigger receiver I/O.

DirectBridge currently allocates actual running.id before the first upload POST, while controller persists a job ID only on a terminal result. If importing/restarted-session diagnostics require the actual job ID, persist an optional job-assigned callback in extension storage before first receiver I/O. Otherwise explicitly report unknown; never infer a receiver job ID from the session UUID or claim it is known after worker loss.

Resume must validate existing browser tab identity, extension review origin/path and session query before focusing reviewTabId; Chrome tab IDs can outlive a navigation. Source resume must use the browser documentId-bound probe and same session. A source or review tab that is missing, navigated or stale cannot silently become a new capture/import. If reopening a review page for the same staged session is supported, it must keep immutable bytes/SHA, original source-document validation and existing attempts; it is not a new session.

## Concurrency / adversarial requirements

1. Revalidate state after every asynchronous browser probe. Do not act on a cached staged phase if another trusted page has since claimed importing.
2. Popup cancel must atomically permit only pre-import phases. If confirm wins the transaction, return protected HOLD; do not call the old broad cancelRow helper in a way that reaches cancelPrepared on a stale click. If cancellation wins, queued chunk assembly or confirm cannot resurrect the cancelled row.
3. Concurrent alias clicks must produce one capture/session only. The losing create must inspect or return the existing state without retries or releasing the winner document.
4. Existing staged/held bytes, SHA and attempts remain immutable across resume, back/forward and worker restart. Expired nonprotected disposal must not accidentally sweep importing/unconfirmed/cancelling rows.
5. Keep strict Clean HOLD and explicit Raw distinct. A Clean HOLD result with confirmed rollback can expose the existing unattempted Raw action only through trusted Review plus acknowledgement; never automatic Raw or another Clean attempt.
6. The source page/MAIN cannot issue a trusted resume, popup-cancel or confirmation, including forged runtime messages with same-shaped metadata.

## Required narrow proof

Actual isolated Chrome proof should exercise Advanced alias with both viewer actions, one selected textured part, exact trusted staged SHA and zero downloads for Send. Cover staged duplicate click, capture cancellation, source/review navigation, stale tab reuse, expiry, SW interruption and all three protected phases. Node tests should assert no receiver method calls for preview/status/resume and stale popup cancel; native isolated Clean/Raw receipts and P02/standalone Download regressions remain necessary for final source QA acceptance. This advisory itself does not claim those tests passed.
