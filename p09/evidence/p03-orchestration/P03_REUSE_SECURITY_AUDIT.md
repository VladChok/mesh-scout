# P03 bounded reuse/security audit

Read-only source audit at `3a1eb4b7e4303893a112c68ad8771041072507a5`; no repo, installed app, GUI, receiver or private-profile operation. This is architecture evidence, not runtime acceptance.

## Reuse points

- `vendor/webglripper/viewer.js:825` (`open`) already creates the full closed-shadow overlay with rendered 3D, all/none/invert and per-mesh selection, per-mesh texture information, format and Download/Cancel. `finish` at1080–1120 resolves `{selected,format,compact}`. Keep this viewer and its MIT attribution; add only a narrowly annotated adapter action/result.
- `webglripper.js:4499` (`finishCapture`) owns the *same* captured scene. It waits for viewer choice, reads only chosen textures and hands selected meshes to `writeExport` at4193. Build the selected GLB exactly once here. Never re-trigger capture from the selected-send flow.
- `saveBlob` at3421 already suppresses downloads for a direct rid and streams the actual Blob through `meshScoutWireGLB`. The transport has256KiB chunks and32MiB cap. Reuse byte transport, but do not reuse the global direct-rid lifetime for reviewed transfer.
- `ripper-bridge.js:23` intentionally sets `show_preview:!rid`: P03 needs an explicit new review mode, not flipping normal P02 behavior. `direct-page-bridge.js` listens only while an extension runtime capture command is pending, but its120s timer currently includes preview time.
- `DirectBridge.start:244` contacts `/health` *before* capture and holds global running ownership through capture/upload. Add a reviewed-Blob entry point that does health only after a trusted explicit Send, reusing authenticated upload/SHA/poll/cancel/receipt handling. Do not leave DCC jobs/health sessions open while the person reviews geometry.

## Trust decision

MAIN-world viewer controls, closed shadow root, model metadata and DOM events cannot authorize Maya import. Rids are visible in page events, not secrets. Page-authored/synthetic ready/send events may notify or supply untrusted bytes only. Do not use `Event.isTrusted` on the MAIN button as the privileged authorization boundary.

Smallest robust design: extension-originated `REVIEW_START` arms bounded capture/staging; viewer's **Send selected** prepares that exact selected blob; an **extension-origin** confirmation/action sends the staged SHA in explicit Clean/Raw mode. A compact popup confirmation is the simplest trusted surface alongside the existing viewer. If no extension-owned confirmation surface is implemented, one-button MAIN-event→upload would violate Issue21. An extension-origin UI iframe can work but adds WAR/clickjacking/session-frame complexity, so do not introduce it merely to avoid one trusted confirmation.

Stage a GLB only for an active extension-started session, exact tab/frame/**documentId** and bounded transfer generation. Use Chrome-supplied sender document identity (or the `InjectionResult.documentId` from an isolated scripting handshake), not an arbitrary page-provided document nonce. Existing manifest already has scripting/tabs permissions; no new webNavigation privilege is needed solely for this.

## Proposed narrow contract

1. Trusted extension `REVIEW_START{tabId,frameId:0}`: validate enabled Ripper/http(s), generate random reviewId, record tab/frame/document identity, phase and expiry. It never starts a DCC request. Do not serialize reviewed bytes into per-tab model catalog.
2. Content `REVIEW_READY` and `REVIEW_CHUNK`: accept only Chrome sender tab/frame/document matching the armed session; sequence, length, known generation and total bound. Page metadata is bounded/sanitized and is never upload authority. Reject stale/wrong-tab/frame/document/replayed/unsolicited data without creating an upload.
3. Completed stage: immutable exact GLB bytes, extension-computed SHA/length, safe selection metadata (indices/names/counts/texture availability), actual parsed GLB counts. Enforce GLB2 header/length/MIME and32MiB limit before readiness. Metadata claims are not independent source-provenance proof.
4. Trusted extension `REVIEW_SEND{reviewId,expectedSHA,mode:'clean'|'raw',rawConfirmed}`: recheck current tab/document and expiry, atomically claim this mode/attempt, validate immutable bytes again, and invoke the existing DirectBridge upload. A website message with an apparent command type must be rejected by background's extension-page sender gate. Never accept target/route/auth headers from MAIN.
5. Clean HOLD keeps original selected bytes/artifacts available. An explicit extension-origin **new** Raw confirmation may create a new job consuming exactly that same staged SHA. No automatic fallback, recapture, fresh export or repeated Clean attempt. Unknown/old receiver Raw support must HOLD, not silently reuse a legacy generic import and call it safe Raw.
6. Separate deadlines: bounded frame capture, bounded chunk transfer and explicit longer preview/stage TTL. Page review must not inherit DirectBridge's120s capture/upload timer. Use extension-origin IndexedDB for a bounded immutable stage if MV3 worker suspension must survive; storage.session's10MiB limit does not fit32MiB. A memory-only implementation must explicitly expire/HOLD after restart, never reconstruct a trusted Send from page data.
7. Invalidate on tab loading/reload/url navigation/removal, stop, pagehide and cancellation; back/forward must not revive a consumed session. Page-triggered cancellation may reduce capability but never import. Protect one staging/session budget globally and an atomic per-session mode claim so concurrent clicks cannot duplicate upload.
8. Cancellation before upload simply disposes pending/staged state, no DCC call. During upload reuse P02's authoritative cancel result; reject-cancel must remain unconfirmed, never pretend rollback.

## Concrete source hazard

`meshScoutDirectRid` is module-global. `onCommand` at4678/4684 overwrites it before `requestCapture`'s busy guard at4446. Thus a page command during an existing viewer/export can mutate that export's route. P03 must bind its review/rid/context to the actual `CaptureSession`/export operation and reject busy commands before mutating the route. Test this explicitly; simply enabling `show_preview` for a global rid is unsafe.

For reviewed Maya export force GLB/uncompressed and no center shift; retain raw position metadata for backend Raw. Do not add a new topology weld in the exporter. Upstream row-compaction flags need a scoped byte/selection oracle if changed; do not disable P02 behavior globally. The strict backend seam-weld Clean pass remains separate; Raw must not run it. Preserve Download/Cancel upstream behavior; do not send OBJ/STL/ZIP or the first incidental output to a Maya slot.

## Suggested file ownership

- Bridge/viewer worker: annotated vendor viewer/engine adapter, ripper-bridge/direct-page-bridge and a narrow new review-session transport module plus its tests. Avoid popup/backend files owned elsewhere.
- Coordinator/extension integrator: background authorization handlers, compact popup trusted review confirmation, DirectBridge reviewed-Blob mode entry and mode-specific truthful receipt formatting. Agree message schema before parallel edits.
- Backend/QA worker: explicit safe Raw capability/transaction or honest HOLD, receiver allowlist/provenance, isolated DCC QA only. Do not conflate `clean_maya:false` with proof of safe Raw.
- Reviewer: wrong sender/session/document, spoof/replay, timeouts/suspend/navigation, size/chunk integrity, concurrent mode claims, same-byte SHA and no download-on-Send. Preserve all prior P02 cancel/privacy tests.

## Gate disposition

**Architecture feasible with limits**, no viewer rebuild or FORGE runtime work required. No blocking unknown dependency at this audit level. Security blocks an implementation that trusts MAIN Send or carries a global mutable rid through review. Safe Raw is a backend gate for the coordinator's separate audit; if absent, explicit Raw HOLD is required by Issue21 rather than widening acceptance.
